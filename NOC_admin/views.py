import ipaddress
import requests
from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse
from .forms import CustVyosForm
from .models import cust_vyos, UsedIPPool, Customer1, vyos1

# Your VyOS device/details
VYOS_API_URL = "https://10.44.0.209/configure"
VYOS_API_KEY = "vyos123"

ALLOC_POOL = ipaddress.ip_network("10.1.0.0/16")
RESERVED_NETWORKS = [
    ipaddress.ip_network("10.1.0.0/24")
]





def required_cidr(no_of_users):
    mapping = [
        (1, 30), (5, 29), (13, 28), (29, 27),
        (61, 26), (125, 25), (253, 24), (509, 23), (1021,22), (2045,21)
    ]
    for limit, cidr in mapping:
        if no_of_users <= limit:
            return cidr
    return 24


'''def allocate_next_subnet(prefixlen):
    used_networks = [ipaddress.ip_network(u.network) for u in UsedIPPool.objects.order_by("id")]
    for candidate in ALLOC_POOL.subnets(new_prefix=prefixlen):
        if not any(candidate.overlaps(u) for u in used_networks):
            return candidate
    raise RuntimeError("No available subnet in allocation pool")'''

def allocate_next_subnet(prefixlen):
    used_networks = [
        ipaddress.ip_network(u.network)
        for u in UsedIPPool.objects.order_by("id")
    ]

    for candidate in ALLOC_POOL.subnets(new_prefix=prefixlen):

        # ❌ Skip reserved ranges
        if any(candidate.overlaps(r) for r in RESERVED_NETWORKS):
            continue

        # ❌ Skip already used ranges
        if any(candidate.overlaps(u) for u in used_networks):
            continue

        return candidate

    raise RuntimeError("No available subnet in allocation pool")



def compute_unique_subnet_id_from_pk(pk):
    """
    Use pk as base subnet_id. If used, increment until free.
    This meets your requirement to generate subnet_id using cust_vyos PK values.
    """
    base = int(pk)
    sid = base
    while UsedIPPool.objects.filter(subnet_id=sid).exists():
        sid += 1
    return sid

def vyos_post(payload):
    return requests.post(
        VYOS_API_URL,
        json=payload,
        verify=False,
        proxies={"http": None, "https": None},
        timeout=15
    )

def create_qinq(request):
    form = CustVyosForm(request.POST or None)
    qinq_applied = False
    dhcp_applied = False
    dns_applied = False

    if request.method == "POST" and form.is_valid():

        # ---------------------------
        # 1️⃣ Load selected customer and vyos (PostgreSQL)
        # ---------------------------
        customer_id = request.POST.get("customer")
        if not customer_id:
            messages.error(request, "Please select a customer.")
            return redirect("create_qinq")

        try:
            pg_customer = Customer1.objects.using("remote_pg").get(id=customer_id)
        except Customer1.DoesNotExist:
            messages.error(request, "Customer not found in PostgreSQL.")
            return redirect("create_qinq")

        vyos_id = request.POST.get("vyos")
        if not vyos_id:
            messages.error(request, "Please select a vyos.")
            return redirect("create_qinq")

        try:
            pg_vyos = vyos1.objects.using("remote_pg").get(instance_id=vyos_id)
        except vyos1.DoesNotExist:
            messages.error(request, "vyos not found in PostgreSQL.")
            return redirect("create_qinq")        


        # ---------------------------
        # 2️⃣ Build QinQ object (SQLite)
        # ---------------------------
        obj = form.save(commit=False)
        obj.customer_id = customer_id
        obj.vyos_id = vyos_id
        obj.no_of_users = (pg_customer.total_users)*(pg_customer.max_concurrent_sessions)
        obj.svlan = pg_vyos.svlan
        #obj.cvlan = pg_vyos.cvlan_start
        obj.cvlan = int(request.POST.get("cvlan"))
        obj.lan_interface = pg_vyos.lan_interface
        '''obj.no_of_users=2000
        obj.svlan = 201
        obj.cvlan = 21
        obj.lan_interface = 'eth1' '''
        
        # ---------------------------
        # 3️⃣ Allocate subnet
        # ---------------------------
        needed_prefix = required_cidr(obj.no_of_users)
        subnet = allocate_next_subnet(needed_prefix)

        # FIRST USABLE HOST = gateway
        hosts = list(subnet.hosts())

        '''if len(hosts) < obj.no_of_users + 2:
            messages.error(request, "Not enough usable hosts for DHCP pool — rolled back.")
            return redirect("create_qinq")'''
        
        required_hosts = 1 + obj.no_of_users   # 1 gateway + pool
        if len(hosts) < required_hosts:
            messages.error(request, "Not enough usable hosts — rolled back.")
            return redirect("create_qinq")


        gateway_ip = hosts[0]
        pool_start = hosts[1]
        pool_end = hosts[obj.no_of_users]

        obj.ip_address = f"{gateway_ip}/{subnet.prefixlen}"
        obj.ntw_address = str(subnet)
        obj.dhcp_pool_start = str(pool_start)
        obj.dhcp_pool_end = str(pool_end)
        obj.subnet_mask = subnet.prefixlen

        # ---------------------------
        # 4️⃣ Generate UNIQUE Subnet ID
        # ---------------------------
        last = cust_vyos.objects.order_by("-id").first()
        subnet_id = (last.id + 1) if last else 1

        # ---------------------------
        # 5️⃣ Apply QinQ Config FIRST
        # ---------------------------
        payload_qinq = {
            "key": VYOS_API_KEY,
            "commands": [
                {
                    "op": "set",
                    "path": [
                        "interfaces", "ethernet", obj.lan_interface,
                        "vif-s", str(obj.svlan), "vif-c", str(obj.cvlan),
                        "address", obj.ip_address
                    ]
                },
                {
                    "op": "set",
                    "path": [
                        "interfaces", "ethernet", obj.lan_interface,
                        "vif-s", str(obj.svlan), "vif-c", str(obj.cvlan),
                        "ip", "adjust-mss", "1452"
                    ]
                }, 
                {
                    "op": "set",
                    "path": [
                        "interfaces", "ethernet", obj.lan_interface,
                        "vif-s", str(obj.svlan), "vif-c", str(obj.cvlan),
                        "mtu", "1492"
                    ]
                }               
            ]
        }

        try:
            #r1 = requests.post(VYOS_API_URL, json=payload_qinq, verify=False)
            r1 = vyos_post(payload_qinq)
            if r1.status_code != 200:
                messages.error(request, f"VyOS QinQ error: {r1.text}")
                return redirect("create_qinq")
            qinq_applied = True
        except Exception as e:
            messages.error(request, f"VyOS API failed: {e}")
            return redirect("create_qinq")

        # ---------------------------
        # 6️⃣ Apply DHCP Config
        # ---------------------------
        custId = pg_customer.name.replace(" ", "_")
        interface_ip_only = str(gateway_ip)
        

        payload_dhcp = {
            "key": VYOS_API_KEY,
            "commands": [
                {
                    "op": "set",
                    "path": [
                        "service", "dhcp-server", "shared-network-name", custId,
                        "subnet", obj.ntw_address, "option", "default-router", interface_ip_only
                    ]
                },
                {
                    "op": "set",
                    "path": [
                        "service", "dhcp-server", "shared-network-name", custId,
                        "subnet", obj.ntw_address, "option", "name-server", interface_ip_only
                    ]
                },
                {
                    "op": "set",
                    "path": [
                        "service", "dhcp-server", "shared-network-name", custId,
                        "subnet", obj.ntw_address, "lease", str(obj.lease_time)
                    ]
                },
                {
                    "op": "set",
                    "path": [
                        "service", "dhcp-server", "shared-network-name", custId,
                        "subnet", obj.ntw_address, "range", "0", "start", obj.dhcp_pool_start
                    ]
                },
                {
                    "op": "set",
                    "path": [
                        "service", "dhcp-server", "shared-network-name", custId,
                        "subnet", obj.ntw_address, "range", "0", "stop", obj.dhcp_pool_end
                    ]
                },
                {
                    "op": "set",
                    "path": [
                        "service", "dhcp-server", "shared-network-name", custId,
                        "subnet", obj.ntw_address, "subnet-id", str(subnet_id)
                    ]
                }
            ]
        }

        try:
            #r2 = requests.post(VYOS_API_URL, json=payload_dhcp, verify=False)
            r2 = vyos_post(payload_dhcp)
            if r2.status_code != 200 or '"success": false' in r2.text:
                # Rollback QinQ if DHCP fails
                rollback_payload = {
                    "key": VYOS_API_KEY,
                    "commands": [
                        {
                            "op": "delete",
                            "path": [
                                "interfaces", "ethernet", obj.lan_interface,
                                "vif-s", str(obj.svlan), "vif-c", str(obj.cvlan)
                            ]
                        }
                    ]
                }
                #requests.post(VYOS_API_URL, json=rollback_payload, verify=False)
                vyos_post(rollback_payload)

                messages.error(request, f"DHCP failed — QinQ rolled back. Error: {r2.text}")
                return redirect("create_qinq")
            dhcp_applied = True
        except Exception as e:
            messages.error(request, f"DHCP API failed: {e}")
            return redirect("create_qinq")
        

        if qinq_applied and dhcp_applied:
            ip_only = str(ipaddress.ip_interface(obj.ip_address).ip)

            payload_dns = {
                "key": VYOS_API_KEY,
                "commands": [
                    {
                        "op": "set",
                        "path": [
                            "service", "dns", "forwarding",
                            "listen-address", ip_only
                        ]
                    },
                    {
                        "op": "set",
                        "path": [
                            "service", "dns", "forwarding",
                            "allow-from", obj.ntw_address
                        ]
                    }
                    
                ]
            }
            try:
                r3 = vyos_post(payload_dns)
                if r3.status_code != 200 or '"success": false' in r3.text:
                    raise RuntimeError(r3.text)

                dns_applied = True

            except Exception as e:
                # 🔥 DNS failed → rollback everything
                rollback_payload = {
                    "key": VYOS_API_KEY,
                    "commands": [
                        {
                            "op": "delete",
                            "path": [
                                "service", "dns", "forwarding",
                                "listen-address", ip_only
                            ]
                        },
                        {
                        "op": "delete",
                        "path": [
                            "service", "dhcp-server",
                            "shared-network-name", custId
                            ]
                        },
                        {
                        "op": "delete",
                        "path": [
                            "interfaces", "ethernet", obj.lan_interface,
                            "vif-s", str(obj.svlan), "vif-c", str(obj.cvlan)
                            ]
                        }
                    ]
                }

                vyos_post(rollback_payload)

                messages.error(
                    request,
                    f"DNS failed — DHCP + QinQ rolled back. Error: {e}"
                )
                return redirect("create_qinq")
        
        # ---------------------------
        # 7️⃣ Save to SQLite only after BOTH succeed
        # ---------------------------
        if qinq_applied and dhcp_applied and dns_applied:
            obj.save()

            UsedIPPool.objects.create(
                network=str(subnet),
                gateway_ip=str(gateway_ip),
                start_ip=str(pool_start),
                end_ip=str(pool_end),
                assigned_to=obj,
                subnet_id=subnet_id,
            )

            messages.success(request, "QinQ + DHCP + DNS applied successfully!")
            return redirect("create_qinq")

    # ---------------------------
    # GET VIEW
    # ---------------------------
    #customer_list = Customer1.objects.using("remote_pg").all()
    used_customers = cust_vyos.objects.values_list("customer_id", flat=True)
    customer_list = (
    Customer1.objects.using('remote_pg')
    .exclude(id__in=list(used_customers))
    )
    qinq_list = cust_vyos.objects.all()
    used_ip = UsedIPPool.objects.all()
    pg_customers = {
        c.id: c.name
        for c in Customer1.objects.using("remote_pg").all()
    }
    for q in qinq_list:
        q.customer_name = pg_customers.get(q.customer_id, "Unknown")
    
    vyos_list = vyos1.objects.using('remote_pg').all()
    return render(request, "NOC_admin/create_qinq.html", {
        "form": form,
        "customer_list": customer_list,
        "qinq_list": qinq_list,
        "UsedIP": used_ip,
        "pg_customers": pg_customers,
        "vyos_list": vyos_list
    })



def _rollback_delete_qinq_device(qinq_obj):
    """
    Try to remove the QinQ interface we set earlier on VyOS.
    Called when DHCP creation fails, or other unrecoverable errors happen.
    """
    payload = {
        "key": VYOS_API_KEY,
        "commands": [
            {
                "op": "delete",
                "path": [
                    "interfaces", "ethernet", qinq_obj.lan_interface,
                    "vif-s", str(qinq_obj.svlan), "vif-c", str(qinq_obj.cvlan)
                ]
            }
        ]
    }
    try:
        #requests.post(VYOS_API_URL, json=payload, verify=False, timeout=10)
        vyos_post(payload)
    except:
        # swallow exceptions — rollback best-effort
        pass


'''def delete_qinq(request, pk):
    try:
        obj = cust_vyos.objects.get(pk=pk)
    except cust_vyos.DoesNotExist:
        messages.error(request, "QinQ entry not found.")
        return redirect("create_qinq")
    custID = obj.customer_id
    pg_customers = {
        c.id: c.name
        for c in Customer1.objects.using("remote_pg").all()
    }
    custName = str(pg_customers[custID].replace(" ","_"))
    # delete device config
    payload = {
        "key": VYOS_API_KEY,
        "commands": [
            {
                "op": "delete",
                "path": [
                    "interfaces", "ethernet", obj.lan_interface,
                    "vif-s", str(obj.svlan), "vif-c", str(obj.cvlan)
                ]
            },
            {
                "op": "delete",
                "path": [
                    "service", "dhcp-server", "shared-network-name", custName
                ]
            }
        ]
    }

    try:
        #r = requests.post(VYOS_API_URL, json=payload, verify=False, timeout=15)
        r = vyos_post(payload)
    except Exception as e:
        messages.error(request, f"VyOS delete connection failed: {e}")
        return redirect("create_qinq")

    if r.status_code != 200:
        messages.error(request, f"VyOS delete returned error: {r.text}")
        # continue with DB deletions anyway
    # delete local UsedIPPool rows and QinQ record
    UsedIPPool.objects.filter(assigned_to=obj).delete()
    obj.delete()
    messages.success(request, "QinQ deleted (device + DB).")
    return redirect("create_qinq")'''

def delete_qinq(request, pk):

    # ----------------------------------------------------
    # 1️⃣ Fetch QinQ object from SQLite
    # ----------------------------------------------------
    try:
        obj = cust_vyos.objects.get(pk=pk)
    except cust_vyos.DoesNotExist:
        messages.error(request, "QinQ entry not found.")
        return redirect("create_qinq")

    # ----------------------------------------------------
    # 2️⃣ Get customer name from PostgreSQL
    # ----------------------------------------------------
    try:
        cust = Customer1.objects.using("remote_pg").get(id=obj.customer_id)
        custName = cust.name.replace(" ", "_")
    except Customer1.DoesNotExist:
        messages.error(request, "Customer not found in PostgreSQL.")
        return redirect("create_qinq")

    # ----------------------------------------------------
    # 3️⃣ Build ONE VyOS delete payload (single commit)
    # ----------------------------------------------------
    payload = {
        "key": VYOS_API_KEY,
        "commands": [
            {
                "op": "delete",
                "path": [
                    "interfaces", "ethernet", obj.lan_interface,
                    "vif-s", str(obj.svlan), "vif-c", str(obj.cvlan)
                ]
            },
            {
                "op": "delete",
                "path": [
                    "service", "dhcp-server", "shared-network-name", custName
                ]
            }
        ]
    }

    # ----------------------------------------------------
    # 4️⃣ Send VyOS API request
    # ----------------------------------------------------
    try:
        r = vyos_post(payload)       # your wrapper
    except Exception as e:
        messages.error(request, f"VyOS delete API failed: {e}")
        return redirect("create_qinq")

    # ----------------------------------------------------
    # 5️⃣ Validate VyOS output (must be success==true)
    # ----------------------------------------------------
    try:
        resp = r.json()
    except:
        messages.error(request, f"Invalid VyOS response: {r.text}")
        return redirect("create_qinq")

    if not resp.get("success", False):
        messages.error(request, f"VyOS deletion failed: {resp.get('error')}")
        return redirect("create_qinq")

    # ----------------------------------------------------
    # 6️⃣ If API success → THEN delete from database
    # ----------------------------------------------------
    UsedIPPool.objects.filter(assigned_to=obj).delete()
    obj.delete()

    messages.success(request, "QinQ deleted successfully (VyOS + Database).")
    return redirect("create_qinq")



def get_customer_users(request):
    """
    AJAX endpoint called by front-end when a customer is selected.
    Returns json with no_of_users, svlan, cvlan, qinq_interface.
    """
    cust_id = request.GET.get("customer_id")
    if not cust_id:
        return JsonResponse({}, status=400)
    try:
        cust = Customer1.objects.using("remote_pg").get(id=cust_id)
        return JsonResponse({
            "no_of_users": (cust.total_users)*(cust.max_concurrent_sessions),
        })
    except Customer1.DoesNotExist:
        return JsonResponse({}, status=404)
    
'''def get_vyos_details(request):
    """
    AJAX endpoint called by front-end when a vyos is selected.
    Returns json with no_of_users, svlan, cvlan, qinq_interface.
    """
    print(10)
    vyos_id = request.GET.get("vyos_id")
    if not vyos_id:
        return JsonResponse({}, status=400)
    try:
        vyos = vyos1.objects.using("remote_pg").get(instance_id=vyos_id)
        
        print(vyos.cvlan_start)
        return JsonResponse({
            "svlan": vyos.svlan,
            "cvlan": vyos.cvlan_start,
            "lan_interface": vyos.lan_interface or ""
        })
    except vyos1.DoesNotExist:
        return JsonResponse({}, status=404)'''

def get_vyos_details(request):
    vyos_id = request.GET.get("vyos_id")
    if not vyos_id:
        return JsonResponse({}, status=400)

    try:
        vyos = vyos1.objects.using("remote_pg").get(instance_id=vyos_id)

        # all possible CVLANs
        all_cvlans = list(range(vyos.cvlan_start, vyos.cvlan_end + 1))

        # already used CVLANs for this vyos
        used_cvlans = set(
            cust_vyos.objects
            .filter(vyos_id=vyos_id)
            .values_list("cvlan", flat=True)
        )

        available_cvlans = [c for c in all_cvlans if c not in used_cvlans]

        return JsonResponse({
            "svlan": vyos.svlan,
            "lan_interface": vyos.lan_interface or "",
            "available_cvlans": available_cvlans,
        })

    except vyos1.DoesNotExist:
        return JsonResponse({}, status=404)

