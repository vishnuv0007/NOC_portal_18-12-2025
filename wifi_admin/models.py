from django.db import models

# Create your models here.
class circles(models.Model):
    circle_name = models.CharField(max_length=100)
    circle_code = models.CharField(max_length=5, unique=True)
    cvlan_starting = models.IntegerField()
    cvlan_ending = models.IntegerField()

    def __str__(self):
        return f"{self.circle_name} ({self.circle_code})"
    
class ba(models.Model):
    ba_name = models.CharField(max_length=100)
    ba_code = models.CharField(max_length=5,unique=True)
    circle = models.ForeignKey(
        circles, 
        on_delete=models.CASCADE,
        to_field='circle_code',   # <-- Link to circle_code instead of id
        db_column='circle_code'   # <-- Column name in database
    )
    def __str__(self):
        return f"{self.ba_name} ({self.ba_code})"

'''class vyos(models.Model):
    circle = models.ForeignKey(
        circles, 
        on_delete=models.CASCADE,
        to_field='circle_code',   # <-- Link to circle_code instead of id
        db_column='circle_code'   # <-- Column name in database
    )
    ba = models.ForeignKey(
        ba, 
        on_delete=models.CASCADE,
        to_field='ba_code',   # <-- Link to circle_code instead of id
        db_column='ba_code'   # <-- Column name in database
    )
    vyos_name = models.CharField(max_length=100)
    svlan = models.IntegerField()
    lan_interface = models.CharField(max_length=10)
    ip_address = models.CharField(max_length=20)

    def __str__(self):
        return f"{self.vyos_name}"
    
    def save(self, *args, **kwargs):
        # Auto-fill circle from BA
        self.circle = self.ba.circle  
        super().save(*args, **kwargs)'''

class vyos(models.Model):
    circle = models.ForeignKey(
        circles, 
        on_delete=models.CASCADE,
        to_field='circle_code',
        db_column='circle_code'
    )
    ba = models.ForeignKey(
        ba, 
        on_delete=models.CASCADE,
        to_field='ba_code',
        db_column='ba_code'
    )
    instance_id = models.IntegerField(null=True, blank=True)
    location = models.CharField(max_length=100, null=True, blank=True)
    api_endpoint = models.URLField(max_length=200, null=True, blank=True)

    vyos_name = models.CharField(max_length=150, blank=True, null=True)

    svlan = models.IntegerField()
    lan_interface = models.CharField(max_length=20)   # can be eth0, eth1, etc
    ip_address = models.CharField(max_length=20)

    def __str__(self):
        return self.vyos_name or "VyOS"

    def save(self, *args, **kwargs):
    # Always set circle based on BA
        if self.ba:
            self.circle = self.ba.circle

        creating = self.pk is None
        super().save(*args, **kwargs)

        if creating:
            self.vyos_name = f"VyOS Instance {self.instance_id} - {self.location}"
            super().save(update_fields=["vyos_name"])