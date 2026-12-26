
from django import forms

from .models import Ticket, TicketMessage


class TicketCreateForm(forms.ModelForm):
    first_message = forms.CharField(
        label="متن پیام",
        widget=forms.Textarea(attrs={
            "rows": 5,
            "placeholder": "مشکل خود را توضیح دهید...",
        })
    )

    class Meta:
        model = Ticket
        fields = ["subject", "category", "priority"]

        widgets = {
            "subject": forms.TextInput(attrs={
                "placeholder": "موضوع تیکت"
            }),
        }


class TicketMessageForm(forms.ModelForm):
    class Meta:
        model = TicketMessage
        fields = ["body"]

        widgets = {
            "body": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "پیام خود را بنویسید...",
            }),
        }
