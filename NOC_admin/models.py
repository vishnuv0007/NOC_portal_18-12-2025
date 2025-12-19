from django.db import models
import uuid
# from wifi_admin.models import vyos   # enable if you have vyos model


class Customer1(models.Model):
    """
    Mirror of your remote PostgreSQL table customers_customer.
    Django will NOT manage this table (managed = False).
    """
    id = models.BigAutoField(primary_key=True)
    is_active = models.BooleanField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()
    enable_otp_login = models.BooleanField()
    enable_password_login = models.BooleanField()

    session_timeout = models.IntegerField()
    throttle_bandwidth_down = models.IntegerField()
    throttle_bandwidth_up = models.IntegerField()
    daily_data_limit_mb = models.IntegerField()
    idle_timeout = models.IntegerField()
    max_concurrent_sessions = models.IntegerField()
    #bandwidth_up = models.IntegerField()
    #bandwidth_down = models.IntegerField()
    data_limit_mb = models.IntegerField()
    time_limit_minutes = models.IntegerField()
    #enforce_mac_binding = models.BooleanField()

    cvlan = models.IntegerField()
    svlan = models.IntegerField()

    ip_ranges = models.JSONField(null=True, blank=True)

    qos_mode = models.CharField(max_length=255, blank=True)
    name = models.CharField(max_length=255)
    slug = models.CharField(max_length=255, blank=True)
    qinq_interface = models.CharField(max_length=255, blank=True)
    logo = models.CharField(max_length=255, blank=True)
    welcome_message = models.TextField(blank=True)
    terms_url = models.CharField(max_length=255, blank=True)
    contact_person = models.CharField(max_length=255, blank=True)
    contact_email = models.CharField(max_length=255, blank=True)
    contact_phone = models.CharField(max_length=255, blank=True)
    otp_login_message = models.CharField(max_length=255, blank=True)
    wan_interface = models.CharField(max_length=255, blank=True)
    ba = models.CharField(max_length=255, blank=True)
    circle = models.CharField(max_length=255, blank=True)
    company = models.CharField(max_length=255, blank=True)
    location = models.CharField(max_length=255, blank=True)
    mac_binding = models.BooleanField()
    total_users = models.IntegerField(default=1)

    class Meta:
        db_table = "customers_customer"
        managed = False

    def __str__(self):
        return self.name
    
class vyos1(models.Model):
    instance_id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=100)
    svlan = models.IntegerField()
    cvlan_start = models.IntegerField()
    cvlan_end = models.IntegerField()
    lan_interface = models.CharField(max_length=10)

    class Meta:
        db_table = "vyos_instances"
        managed = False

    def __str__(self):
        return self.name


class cust_vyos(models.Model):

    customer_id = models.IntegerField()   # ID of Customer1 from PostgreSQL
    vyos_id = models.IntegerField()

    svlan = models.IntegerField()
    cvlan = models.IntegerField()
    no_of_users = models.IntegerField(default=1)
    lan_interface = models.CharField(max_length=10)
    lease_time = models.IntegerField()

    ip_address = models.CharField(max_length=50, blank=True)
    subnet_mask = models.IntegerField(default=24)

    ntw_address = models.CharField(max_length=50, blank=True)
    dhcp_pool_start = models.CharField(max_length=50, blank=True)
    dhcp_pool_end = models.CharField(max_length=50, blank=True)

    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)

    def __str__(self):
        # Safe lookup from PostgreSQL
        try:
            c = Customer1.objects.using('remote_pg').get(id=self.customer_id)
            return c.name
        except:
            return f"Customer {self.customer_id}"



class UsedIPPool(models.Model):
    """
    Local table storing allocated networks and the subnet_id used for VyOS.
    """
    network = models.CharField(max_length=50)
    gateway_ip = models.CharField(max_length=50)
    start_ip = models.CharField(max_length=50)
    end_ip = models.CharField(max_length=50)
    assigned_to = models.ForeignKey(cust_vyos, on_delete=models.CASCADE)
    subnet_id = models.IntegerField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    def __str__(self):
        return f"{self.network} -> QinQ {self.assigned_to_id} (subnet_id={self.subnet_id})"
