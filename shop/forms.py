from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Category, Product, Profile, Supplier


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(label="Имя", max_length=50)
    email = forms.EmailField(label="Email")
    phone = forms.CharField(label="Телефон", max_length=30, required=False)
    address = forms.CharField(label="Адрес доставки", max_length=200, required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "email", "phone", "address", "password1", "password2")

    def save(self, commit=True):
        user = super().save(commit)
        user.profile.phone = self.cleaned_data["phone"]
        user.profile.address = self.cleaned_data["address"]
        user.profile.save()
        return user


class ProfileForm(forms.Form):
    first_name = forms.CharField(label="Имя", max_length=50)
    email = forms.EmailField(label="Email")
    phone = forms.CharField(label="Телефон", max_length=30, required=False)
    address = forms.CharField(label="Адрес доставки", max_length=200, required=False)


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "category", "supplier", "price", "stock", "description", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}
        fields = ["name", "category", "supplier", "price", "stock", "image", "description", "is_active"]

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]


class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["name", "phone", "email"]


class StaffUserForm(forms.ModelForm):
    """Форма администратора: создание и редактирование любого пользователя."""
    role = forms.ChoiceField(label="Роль", choices=Profile.ROLES)
    phone = forms.CharField(label="Телефон", max_length=30, required=False)
    password = forms.CharField(label="Пароль", widget=forms.PasswordInput, required=False,
                               help_text="При редактировании оставьте пустым, чтобы не менять.")

    class Meta:
        model = User
        fields = ["username", "first_name", "email", "is_active"]
        labels = {"username": "Логин", "first_name": "Имя", "is_active": "Аккаунт активен"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields["role"].initial = self.instance.profile.role
            self.fields["phone"].initial = self.instance.profile.phone
        else:
            self.fields["password"].required = True
            self.fields["is_active"].initial = True

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data["password"]:
            user.set_password(self.cleaned_data["password"])
        role = self.cleaned_data["role"]
        user.is_staff = role == Profile.ADMIN
        user.save()
        user.profile.role = role
        user.profile.phone = self.cleaned_data["phone"]
        user.profile.save()
        return user
