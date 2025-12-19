from django import forms
from .models import cust_vyos

class CustVyosForm(forms.ModelForm):
    class Meta:
        model = cust_vyos
        fields = ["lease_time"]   # only editable field
