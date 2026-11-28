from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm, UserChangeForm
from .models import Produs, Utilizator, Profil, Categorie, Furnizor, TipConexiune, TipMesaj, Departament
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.utils import timezone
from django.conf import settings
import datetime
import random
import re
import logging

logger = logging.getLogger("aplicatie_accesorii_pc")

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

def validate_text(value):
    if value and (not value[0].isupper() or not all(c.isalpha() or c in " -" for c in value)):
        raise ValidationError("Textul trebuie sa inceapa cu litera mare si sa contina doar litere, spatii sau cratime.")

def validate_initiale(value):
    for i in range(len(value) - 1):
        if value[i] in " -" and not value[i + 1].isupper():
            raise ValidationError("Dupa spatiu sau cratima trebuie sa urmeze o litera mare.")

def validate_fara_linkuri(value):
    if re.search(r"https?://|\w+(?:\.\w+){2,}", value, re.IGNORECASE):
        raise ValidationError("Textul nu poate contine linkuri.")

def calculeaza_varsta(data_nasterii):
    azi = datetime.date.today()
    luni = (azi.year - data_nasterii.year) * 12 + azi.month - data_nasterii.month
    if azi.day < data_nasterii.day:
        luni -= 1
    return luni // 12, luni % 12


def genereaza_cod():
    now = str(datetime.datetime.now()).split(" ")
    generator = random.Random(now[1])
    numar = generator.randint(1000000000, 9999999999)
    return now[0].replace("-", "") + str(numar)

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
    nume = forms.CharField(max_length=10, label='Nume', validators=[validate_text, validate_initiale])
    prenume = forms.CharField(max_length=30, label='Prenume', required=False, help_text='Prenumele pot fi separate prin spatiu sau cratima', validators=[validate_text, validate_initiale])
    cnp = forms.CharField(label='CNP', min_length=13, max_length=13, required=False)
    data_nasterii= forms.DateField(label='Data nasterii', widget=forms.DateInput(attrs={"type": "date"},format="%Y-%m-%d"))
    email = forms.EmailField(label='Email')
    email2 = forms.EmailField(label='Confirmare Email')
    telefon = forms.CharField(label='Telefon', help_text="Introduceti numarul cu prefixul tarii, inclusiv +.", required=False)
    mesaj = forms.CharField(widget=forms.Textarea, label='Mesaj, semnati la final cu numele dumneavoastra', validators=[validate_fara_linkuri])
    tip_mesaj= forms.ModelChoiceField(queryset=TipMesaj.objects.all(), empty_label="Neselectat", label="Tip mesaj", error_messages={'required': 'Selectati tipul mesajului.', 'invalid_choice': 'Tipul mesajului ales nu exista.'})
    departament= forms.ModelChoiceField(queryset=Departament.objects.none(), empty_label="Neselectat", label="Departament destinatie", error_messages={'required': 'Selectati departamentul destinatar.', 'invalid_choice': 'Departamentul ales nu este disponibil pentru acest tip de mesaj.'})
    subiect = forms.CharField(max_length=100, label='Subiect', validators=[validate_text, validate_fara_linkuri])
    min_zile = forms.IntegerField(max_value=30, label='Minim zile asteptare: reclamatie 3, intrebare 2, review 4, cerere 4, programare 1. Maxim 30.', validators=[validate_strict_positive])
    imagine1 = forms.ImageField(label="Imagine 1", required=False)
    imagine2 = forms.ImageField(label="Imagine 2", required=False)
    imagine3 = forms.ImageField(label="Imagine 3", required=False)
    acord_gdpr = forms.BooleanField(label="Sunt de acord cu prelucrarea datelor personale", initial=False, error_messages={"required": "Cererea nu poate fi procesata fara acordul GDPR."})
    cod_cerere = forms.CharField(widget=forms.HiddenInput)
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cod_cerere"].initial=genereaza_cod()
        tip_id=self.data.get("tip_mesaj")
        if tip_id and str(tip_id).isdigit():
            self.fields["departament"].queryset=Departament.objects.filter(tipmesaj__id_tip_mesaj=tip_id)
        logger.debug("Departamentele formularului de contact au fost configurate.")
            
    def clean_data_nasterii(self):
        data_nasterii = self.cleaned_data.get("data_nasterii")
        varsta, _ = calculeaza_varsta(data_nasterii)
        if varsta < 18:
            raise forms.ValidationError("Trebuie sa aveti minimum 18 ani.")
        return data_nasterii
    
    def clean_cnp(self):
        cnp = self.cleaned_data.get("cnp")
        if cnp:
            if cnp.isdecimal() and cnp[0] in "1256":
                an=int(cnp[1:3])
                luna=int(cnp[3:5])
                zi=int(cnp[5:7])
                an+=1900
                if cnp[0] in "56":
                    an+=100
                try:
                    datetime.date(an,luna,zi)
                    return cnp
                except ValueError:
                    pass
            raise forms.ValidationError("CNP-ul contine o data invalida.")
        return cnp
    
    def clean_email(self):
        email = self.cleaned_data.get("email")
        domeniu = email.split("@")[1].lower()
        if domeniu in ["yopmail.com","guerillamail.com"]:
            raise forms.ValidationError("Nu sunt acceptate adrese de email temporare")
        return email
    
    def clean_mesaj(self):
        mesaj = self.cleaned_data.get("mesaj")
        cuvinte = re.findall(r"[^\W_]+", mesaj)
        if not 5 <= len(cuvinte) <= 100 or any(len(cuvant) > 15 for cuvant in cuvinte):
            raise forms.ValidationError("Mesajul trebuie sa aiba 5-100 de cuvinte, fiecare de maximum 15 caractere.")
        return mesaj
    
    def clean_cod_cerere(self):
        cod_cerere = self.cleaned_data.get("cod_cerere")
        if cod_cerere.isdecimal() and len(cod_cerere)==18 and cod_cerere[8]!="0":
            an=int(cod_cerere[0:4])
            luna=int(cod_cerere[4:6])
            zi=int(cod_cerere[6:8])
            try:
                datetime.date(an,luna,zi)
                return cod_cerere
            except ValueError:
                pass
        raise forms.ValidationError("Codul de cerere este invalid. Va rugam sa creeati o noua cerere")
    
    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get("email")
        email2 = cleaned_data.get("email2")
        mesaj = cleaned_data.get("mesaj")
        nume = cleaned_data.get("nume")
        tip_mesaj = cleaned_data.get("tip_mesaj")
        departament = cleaned_data.get("departament")
        min_zile = cleaned_data.get("min_zile")
        cnp = cleaned_data.get("cnp")
        data_nasterii = cleaned_data.get("data_nasterii")

        if email and email2 and email != email2:
            raise forms.ValidationError("Adresele de email nu coincid.")

        if mesaj and nume:
            cuvinte = re.findall(r"[^\W_]+", mesaj)
            semnatura = re.findall(r"[^\W_]+", nume)
            if cuvinte[-len(semnatura):] != semnatura:
                raise forms.ValidationError("Mesajul trebuie sa se termine cu numele dumneavoastra.")

        if tip_mesaj and min_zile is not None:
            if min_zile < tip_mesaj.minim_zile_asteptare:
                raise forms.ValidationError("Pentru acest tip de mesaj trebuie sa asteptati minimum " + str(tip_mesaj.minim_zile_asteptare) + " zile.")

        if cnp and data_nasterii:
            an = int(cnp[1:3]) + (1900 if cnp[0] in "12" else 2000)
            data_cnp = datetime.date(an, int(cnp[3:5]), int(cnp[5:7]))
            if data_cnp != data_nasterii:
                raise forms.ValidationError("CNP-ul nu corespunde datei nasterii.")

        if tip_mesaj and departament:
            if not tip_mesaj.departamente.filter(pk=departament.pk).exists():
                raise forms.ValidationError("Departamentul ales nu accepta acest tip de mesaj.")

        return cleaned_data

class UtilizatorChangeForm(UserChangeForm):
    class Meta:
        model = Utilizator
        fields = "__all__"

    def save(self, commit=True):
        user = super().save(commit=False)
        if "blocat" in self.changed_data:
            if self.cleaned_data["blocat"]:
                user.data_blocarii = timezone.now()
            else:
                user.data_blocarii = None
        if "blocat" in self.changed_data:
            if user.blocat:
                mesaj = "Contul tau a fost blocat."
            else:
                mesaj = "Contul tau a fost deblocat."
            send_mail(
                "Starea contului Conectel",
                mesaj,
                settings.DEFAULT_FROM_EMAIL,
                [user.email]
            )
        if commit:
            user.save()
        return user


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