from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import News, SystemConfig, Theme


class RegistrationForm(UserCreationForm):
    display_name = forms.CharField(label="Ваше имя", max_length=80, required=False)
    email = forms.EmailField(label="Электронная почта", required=False)

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ["username", "display_name", "email", "password1", "password2"]
        labels = {"username": "Логин"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs["class"] = "field"
            field.widget.attrs["autocomplete"] = (
                "new-password"
                if name.startswith("password")
                else {"display_name": "name", "email": "email", "username": "username"}[
                    name
                ]
            )


class SystemSettingsForm(forms.ModelForm):
    class Meta:
        model = SystemConfig
        fields = ["name", "tagline", "registration_open", "active_theme"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["active_theme"].queryset = Theme.objects.filter(installed=True)


class NewsForm(forms.ModelForm):
    class Meta:
        model = News
        fields = ["title", "content", "is_published"]
        widgets = {"content": forms.Textarea(attrs={"rows": 12})}
