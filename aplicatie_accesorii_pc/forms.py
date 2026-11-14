from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from .models import Produs, Utilizator, Profil, Categorie, Furnizor, TipConexiune
from django.core.exceptions import ValidationError
from django.conf import settings

nr = settings.PROD_PER_PAG

def validate_strict_positive(value):
    if not value>0:
        raise ValidationError("Acest câmp trebuie să conțină doar numere strict pozitive")

def validate_procent(value):
    if value>100:
        raise ValidationError("Acest câmp trebuie să conțină doar procente, maxim 100")

def validate_positive(value):
    if not value>=0:
        raise ValidationError("Acest câmp trebuie să conțină doar numere pozitive")

class ProdusForm(forms.Form):
    id_produs = forms.IntegerField(label="ID produs", required=False, validators=[validate_strict_positive])
    categorie = forms.ModelChoiceField(queryset=Categorie.objects.all(), required=False, empty_label="Toate categoriile")
    furnizor = forms.ModelChoiceField(queryset=Furnizor.objects.all(), required=False, empty_label="Toti furnizorii")
    denumire = forms.CharField(max_length=255, required=False)
    descriere = forms.CharField(required=False)
    pret_min = forms.DecimalField(label="Pret minim", max_digits=10, decimal_places=2, required=False, validators=[validate_positive])
    pret_max = forms.DecimalField(label="Pret maxim", max_digits=10, decimal_places=2, required=False, validators=[validate_positive])
    stoc = forms.IntegerField(required=False, validators=[validate_positive])
    wireless = forms.NullBooleanField(required=False, widget=forms.Select(choices=(("unknown", "Toate"), ("true", "Da"), ("false", "Nu"))))
    data_lansare = forms.DateField(label="Data lansarii", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    garantie_luni = forms.IntegerField(label="Garantie (luni)", required=False, validators=[validate_positive])
    greutate_g = forms.DecimalField(label="Greutate (g)", max_digits=10, decimal_places=2, required=False, validators=[validate_positive])
    culori_disponibile = forms.CharField(label="Culori disponibile", required=False, help_text="Separati culorile prin virgula.")
    taguri = forms.MultipleChoiceField(required=False, choices=(("rgb", "RGB"), ("mecanic", "Mecanic"), ("ergonomic", "Ergonomic"), ("silentios", "Silentios"), ("compact", "Compact"), ("usor", "Usor")))
    conexiuni = forms.ModelMultipleChoiceField(queryset=TipConexiune.objects.all(), required=False)
    produse_pe_pagina = forms.ChoiceField(label="Produse pe pagina", choices=((nr, str(nr)), (nr*2, str(nr*2)), (nr*3, str(nr*3))), initial=nr, required=False)
    coloane = forms.ChoiceField(label="Numar coloane", choices=((1, "1"), (2, "2"), (3, "3")), initial=3, required=False)
    
    def clean(self):
        cleaned_data = super().clean()
        pret_min=self.cleaned_data.get('pret_min')
        pret_max=self.cleaned_data.get('pret_max')
        if pret_min is not None and pret_max is not None:
            if pret_min>pret_max:
                raise forms.ValidationError("Pretul minim trebuie sa fie mai mic sau egal cu pretul maxim")
        return cleaned_data


class AdaugareProdusForm(forms.ModelForm):
    pret_furnizor = forms.DecimalField(label="Pret de achizitie (lei)",validators=[validate_positive])
    adaos = forms.DecimalField(label="Adaos comercial (%)",decimal_places=2, help_text="Procent", validators=[validate_positive,validate_procent])
    stoc = forms.IntegerField(initial=0, validators=[validate_positive])
    class Meta:
        model = Produs
        fields = ["denumire", "descriere", "categorie", "furnizor", "stoc", "wireless", "garantie_luni", "greutate_g", "culori_disponibile", "taguri", "conexiuni"]
    def clean(self):
        cleaned_data = super().clean()
        pret_furnizor = cleaned_data.get("pret_furnizor")
        adaos = cleaned_data.get("adaos")
        if pret_furnizor is not None and adaos is not None:
            if pret_furnizor * (1 + adaos / 100) > 99999999.99:
                raise forms.ValidationError("Pretul final depaseste valoarea maxima permisa.")
        return cleaned_data


class ContactForm(forms.Form):
    nume = forms.CharField(max_length=100, label='Nume', required=True)
    email = forms.EmailField(label='Email', required=True)
    mesaj = forms.CharField(widget=forms.Textarea, label='Mesaj', required=True)

class LoginForm(AuthenticationForm):
    ramane_logat = forms.BooleanField(
        required=False,
        initial=False,
        label='Ramaneti logat'
    )

    def clean(self):        
        cleaned_data = super().clean()
        ramane_logat = self.cleaned_data.get('ramane_logat')
        return cleaned_data


class RegisterForm(UserCreationForm):
    telefon = forms.CharField(required=True)
    tara = forms.CharField(initial="Romania", required=True)
    localitate = forms.CharField(required=True)
    abonat_newsletter = forms.BooleanField(label="Abonare la newsletter",required=False)
    judet = forms.CharField(required=False)
    strada = forms.CharField(required=False)
    numar = forms.CharField(required=False)
    bloc = forms.CharField(required=False)
    apartament = forms.CharField(required=False)
    cod_postal = forms.CharField(label="Cod postal", required=False)
    class Meta:
        model = Utilizator
        fields = ("username", "first_name", "last_name", "email", "tara", "telefon", "localitate", "abonat_newsletter", "password1", "password2")
    def clean_telefon(self):
        telefon = self.cleaned_data.get("telefon")
        tara = self.cleaned_data.get("tara","").lower()
        if telefon and tara=="romania":
            if telefon.startswith("+4"):
                telefon = telefon[2:]
            if len(telefon) != 10:
                raise forms.ValidationError("Telefon invalid")
            else:
                telefon = "+4" + telefon
        return telefon
    def clean_tara(self):
        tara = self.cleaned_data.get("tara")
        if len(tara) < 2:
            raise forms.ValidationError("Nu folositi abrevieri pentru tara.")
        return tara
    def clean_localitate(self):
        localitate = self.cleaned_data.get("localitate")
        if len(localitate) < 2:
            raise forms.ValidationError("Nu folositi abrevieri pentru localitate.")
        return localitate
    def save(self, commit=True):
        user = super().save(commit=False)
        user.telefon = self.cleaned_data["telefon"]
        user.tara = self.cleaned_data["tara"]
        user.localitate = self.cleaned_data["localitate"]
        user.abonat_newsletter = self.cleaned_data["abonat_newsletter"]
        if commit:
            user.save()
            campuri_profil = ("judet", "strada", "numar", "bloc", "apartament", "cod_postal")
            if any(self.cleaned_data[camp] for camp in campuri_profil):
                Profil.objects.create(
                utilizator=user,
                judet=self.cleaned_data["judet"],
                strada=self.cleaned_data["strada"],
                numar=self.cleaned_data["numar"],
                bloc=self.cleaned_data["bloc"],
                apartament=self.cleaned_data["apartament"],
                cod_postal=self.cleaned_data["cod_postal"]
                )
        return user


class EditareDateForm(forms.ModelForm):
    telefon = forms.CharField(required=True)
    tara = forms.CharField(initial="Romania", required=True)
    localitate = forms.CharField(required=True)
    abonat_newsletter = forms.BooleanField(label="Abonare la newsletter",required=False)
    judet = forms.CharField(required=False)
    strada = forms.CharField(required=False)
    numar = forms.CharField(required=False)
    bloc = forms.CharField(required=False)
    apartament = forms.CharField(required=False)
    cod_postal = forms.CharField(label="Cod postal", required=False)
    class Meta:
        model = Utilizator
        fields = ("username", "first_name", "last_name", "email", "tara", "telefon", "localitate", "abonat_newsletter")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        try:
            profil = self.instance.profil
        except Profil.DoesNotExist:
            profil = None
        if profil:
            for camp in ("judet", "strada", "numar", "bloc", "apartament", "cod_postal"):
                self.fields[camp].initial = getattr(profil, camp)

    def clean_telefon(self):
        telefon = self.cleaned_data.get("telefon")
        tara = self.cleaned_data.get("tara","").lower()
        if telefon and tara=="romania":
            if telefon.startswith("+4"):
                telefon = telefon[2:]
            if len(telefon) != 10:
                raise forms.ValidationError("Telefon invalid")
            else:
                telefon = "+4" + telefon
        return telefon
    
    def clean_tara(self):
        tara = self.cleaned_data.get("tara")
        if len(tara) < 2:
            raise forms.ValidationError("Nu folositi abrevieri pentru tara.")
        return tara
    def clean_localitate(self):
        localitate = self.cleaned_data.get("localitate")
        if len(localitate) < 2:
            raise forms.ValidationError("Nu folositi abrevieri pentru localitate.")
        return localitate
    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            campuri_profil = ("judet", "strada", "numar", "bloc", "apartament", "cod_postal")
            date_profil = {camp: self.cleaned_data[camp] for camp in campuri_profil}
            if any(date_profil.values()) or Profil.objects.filter(utilizator=user).exists():
                Profil.objects.update_or_create(utilizator=user, defaults=date_profil)
        return user