from django import forms
from .models import circles, ba, vyos

class CircleForm(forms.ModelForm):
    class Meta:
        model = circles
        fields = ['circle_name', 'circle_code', 'cvlan_starting', 'cvlan_ending']

        widgets = {
            'circle_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter Circle Name'
            }),
            'circle_code': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter Circle Code (e.g., KRL for Kerala)'
            }),
            'cvlan_starting': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Starting CVLAN'
            }),
            'cvlan_ending': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ending CVLAN'
            }),
        }

class baForm(forms.ModelForm):
    class Meta:
        model = ba
        fields = ['circle','ba_name', 'ba_code']

        widgets = {
            'circle': forms.Select(attrs={
                'class': 'form-control',
            }),
            'ba_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter BA Name'
            }),
            'ba_code': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter BA Code (e.g., TVM for Trivandrum)'
            }),
            
        }

class vyosForm(forms.ModelForm):
    class Meta:
        model = vyos
        fields = ['ba', 'instance_id', 'location', 'api_endpoint', 'svlan', 'lan_interface', 'ip_address']

        widgets = {
            'ba': forms.Select(attrs={
                'class': 'form-control',
            }),

            'instance_id': forms.NumberInput(attrs={
                'class': 'form-control',
            }),

            'location': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter physical location (e.g., Mumbai POP)'
            }),

            'api_endpoint': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://x.x.x.x/'
            }),

            'svlan': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter SVLAN for this VyOS'
            }),

            'lan_interface': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g., eth0 or eth1'
            }),

            'ip_address': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter IP (x.x.x.x)'
            }),
        }

