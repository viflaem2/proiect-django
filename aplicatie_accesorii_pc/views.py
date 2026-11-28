from django.shortcuts import render, redirect
from django import forms
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from django.db import OperationalError, InterfaceError
from .models import Produs, Categorie, Profil, Departament
from django.http import HttpResponse, HttpResponseForbidden
from datetime import datetime
from django.conf import settings
from .forms import ContactForm, calculeaza_varsta, LoginForm, RegisterForm, EditareDateForm, ProdusForm, AdaugareProdusForm
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.models import Permission
from django.core.mail import send_mail
from django.contrib import messages
import locale
import logging
import json
import re
from pathlib import Path
from django.utils.html import escape

logger = logging.getLogger("aplicatie_accesorii_pc")

class Accesare:
    contor=1
    def __init__(self, ip_client, url="", parametri={}):
        self.id=Accesare.contor
        Accesare.contor+=1
        self.ip_client=ip_client
        self._url=url
        self._data=datetime.now()
        self.parametri=parametri
    def __str__(self):
        return f"url: {self.url()}\npagina: {self.pagina()}\ncalculeaza_data: {self.calculeaza_data()}\nlista_parametri: {self.lista_parametri()}\nAccesare ID: {self.id}\nIP: {self.ip_client}"
    def lista_parametri(self):
        if hasattr(self.parametri, "lists"):
            return [(key, value) for key, values in self.parametri.lists() for value in values]
        return [(key, self.parametri[key]) for key in self.parametri]
    def url(self):
        if not self.parametri:
            return self._url
        if hasattr(self.parametri, "urlencode"):
            return self._url + "?" + self.parametri.urlencode()
        return self._url+"?"+"&".join(f"{key}={value}" for key,value in self.lista_parametri())
    def pagina(self):
        pagina = self._url.replace("/aplicatie_accesorii_pc", "", 1)
        return pagina.rstrip("/") or "/"
    def calculeaza_data(self, format="%A, %#d %B %Y",tip=""):
        locale.setlocale(locale.LC_TIME, "ro")
        match tip:
            case "zi":
                format="%#d %B %Y"
            case "timp":
                format="%H:%M:%S"                
        return f"{self._data.strftime(format).title()}"

accesari=[]
def access(request):
    a=Accesare(ip_client=request.ip,url=request.path,parametri=request.GET)
    print(a)
    accesari.append(a)
    return a

def forbidincrement(request):
    try:
        request.session["nr_403"]+=1
    except KeyError:
        request.session["nr_403"]=1
    return request

def index(request):
    a=access(request)
    return render(request,"aplicatie_accesorii_pc/index.html")

def activeaza_oferta(request):
    if not request.user.is_authenticated:
        return interzis(request, titlu="Eroare afisare oferta", mesaj_personalizat="Nu ai voie sa vizualizezi oferta")
    permisiune = Permission.objects.get(codename="vizualizeaza_oferta", content_type__app_label="aplicatie_accesorii_pc", content_type__model="produs")
    request.user.user_permissions.add(permisiune)
    request.session["oferta_activata"] = True
    messages.success(request, "Ai activat oferta cu succes.")
    return redirect("oferta")


def oferta(request):
    if not request.user.has_perm("aplicatie_accesorii_pc.vizualizeaza_oferta"):
        return interzis(request, titlu="Eroare afisare oferta", mesaj_personalizat="Nu ai voie sa vizualizezi oferta")
    a=access(request)
    return render(request, "aplicatie_accesorii_pc/oferta.html")


def info(request):
    if not request.user.groups.filter(name="Administratori_site").exists():
        return interzis(request, mesaj_personalizat="Nu ai acces la aceasta pagina.")
    a=access(request)
    messages.debug(request, f"Accesarea a fost inregistrata cu ID-ul {a.id}.")
    return render(request,"aplicatie_accesorii_pc/info.html",
        {"data":a.calculeaza_data(tip=a.parametri.get("data"))}
    )

def istoric(request):
    a=access(request)
    return render(request,"aplicatie_accesorii_pc/istoric.html")

def despre(request):
    a=access(request)
    return render(request,"aplicatie_accesorii_pc/despre.html")

def afis_produse(request,nume_categorie=None):
    a=access(request)
    logger.debug("Formularul de filtrare a produselor este procesat.")
    nrPagina=request.GET.get("pagina",1)
    coloana=request.GET.get("coloana", "denumire")
    ordine=request.GET.get("ordine", "a")
    nr_anterior = request.session.get("produse_pe_pagina", settings.PROD_PER_PAG)
    if coloana not in ["denumire", "pret", "stoc"]:
        coloana="denumire"
    if ordine=="d":
        produse=Produs.objects.order_by("-"+coloana)
    else:
        produse=Produs.objects.order_by(coloana)
    nr=settings.PROD_PER_PAG
    col=3
    categorie=None
    if nume_categorie:
        try:
            categorie=Categorie.objects.get(nume=nume_categorie)
        except Categorie.DoesNotExist:
            return HttpResponse("Categoria nu exista.", status=404)
    form = ProdusForm(request.GET or None, initial={"categorie": categorie})
    if categorie:
        form.fields["categorie"].widget = forms.HiddenInput(attrs={"readonly": True})
    if form.is_valid():
        filtre = form.cleaned_data
        if categorie and filtre["categorie"] != categorie:
            logger.warning("Categoria trimisa nu corespunde paginii accesate.")
            form.add_error("categorie", "Categoria nu poate fi modificata.")
        else:
            if filtre["id_produs"]:
                produse = produse.filter(id_produs=filtre["id_produs"])
            if filtre["categorie"]:
                produse = produse.filter(categorie=filtre["categorie"])
            if filtre["furnizor"]:
                produse = produse.filter(furnizor=filtre["furnizor"])
            if filtre["denumire"]:
                produse = produse.filter(denumire__icontains=filtre["denumire"])
            if filtre["descriere"]:
                produse = produse.filter(descriere__icontains=filtre["descriere"])
            if filtre["pret_min"] is not None:
                produse = produse.filter(pret__gte=filtre["pret_min"])
            if filtre["pret_max"] is not None:
                produse = produse.filter(pret__lte=filtre["pret_max"])
            if filtre["stoc"] is not None:
                produse = produse.filter(stoc=filtre["stoc"])
            if filtre["wireless"] is not None:
                produse = produse.filter(wireless=filtre["wireless"])
            if filtre["data_lansare"]:
                produse = produse.filter(data_lansare__date=filtre["data_lansare"])
            if filtre["garantie_luni"] is not None:
                produse = produse.filter(garantie_luni=filtre["garantie_luni"])
            if filtre["greutate_g"] is not None:
                produse = produse.filter(greutate_g=filtre["greutate_g"])
            if filtre["culori_disponibile"]:
                culori = [culoare.strip() for culoare in filtre["culori_disponibile"].split(",")]
                produse = produse.filter(culori_disponibile__contains=culori)
            if filtre["taguri"]:
                produse = produse.filter(taguri__contains=filtre["taguri"])
            if filtre["conexiuni"]:
                produse = produse.filter(conexiuni__in=filtre["conexiuni"]).distinct()
            if filtre["produse_pe_pagina"]:
                nr=int(filtre["produse_pe_pagina"])
            if filtre["coloane"]:
                col=int(filtre["coloane"])
    if nume_categorie:
        produse=produse.filter(categorie__nume=nume_categorie)
    try:
        exista_produse = produse.exists()
    except (OperationalError, InterfaceError):
        logger.critical("Conexiunea la baza de date a esuat.")
        return HttpResponse("Baza de date nu este disponibila momentan.", status=503)
    if not exista_produse:
        messages.info(request, "Filtrele aplicate nu au returnat niciun produs.")
    if nr != nr_anterior:
        messages.warning(request,"In urma repaginarii, este posibil sa sari peste unele produse sau sa le vezi din nou pe cele deja vizualizate.")    
    paginator=Paginator(produse,nr)
    try:
        obPagina = paginator.page(nrPagina)
    except EmptyPage:
        logger.warning("Pagina de produse solicitata nu exista.")
        obPagina=None
        messages.info(request, "Nu mai sunt produse")
    except PageNotAnInteger: 
        obPagina=None
        messages.error(request, "Numarul paginii trebuie sa fie un numar intreg")
    parametri=request.GET.copy()
    parametri.pop("pagina",None)
    if categorie:
        parametri.setdefault("categorie", str(categorie.pk))
    butoane=[]
    taguri=request.GET.getlist("taguri")
    for tag in taguri:
        params=parametri.copy()
        params.setlist("taguri", [t for t in taguri if t!=tag])
        butoane.append((tag, params.urlencode()))
    request.session["produse_pe_pagina"] = nr
    return render(request, 'aplicatie_accesorii_pc/produse.html',
                    {
                        'pagina': obPagina,
                        'parametri': parametri.urlencode(),
                        'butoane' : butoane,
                        'categorie': categorie,
                        'form': form,
                        'coloane': col
                    }
    )

def adaugare_produs(request):
    if not request.user.has_perm("aplicatie_accesorii_pc.add_produs"):
        return interzis(request, titlu="Eroare adaugare produse", mesaj_personalizat="Nu ai voie sa adaugi accesorii PC!")
    a=access(request)
    if request.method == "POST":
        form = AdaugareProdusForm(request.POST)
        if form.is_valid():
            produs = form.save(commit=False)
            pret_furnizor=form.cleaned_data["pret_furnizor"]
            adaos=form.cleaned_data["adaos"]
            produs.pret = round(pret_furnizor * (1 + adaos / 100), 2)
            produs.save()
            form.save_m2m()
            logger.info("Produsul a fost adaugat cu succes.")
            messages.success(request, "Produsul a fost adaugat.")
            return redirect("produs", id=produs.pk)
    else:
        form = AdaugareProdusForm()
    return render(request, "aplicatie_accesorii_pc/adaugare_produs.html", {"form": form})


def afis_produs(request, id):
    a=access(request)
    try:
        produs = Produs.objects.get(pk=id)
    except Produs.DoesNotExist:
        return HttpResponse("Produsul nu exista.", status=404)
    similare = Produs.objects.raw("""
        SELECT *
        FROM aplicatie_accesorii_pc_produs
        WHERE id_categorie = %s AND id_produs != %s
        ORDER BY RANDOM()
        LIMIT 3
    """, [produs.categorie_id, produs.pk])
    return render(request, "aplicatie_accesorii_pc/produs.html", {"produs": produs, "similare": similare})

def contact(request):
    a=access(request)
    if request.method == "POST":
        form = ContactForm(request.POST, request.FILES)
        if form.is_valid():
            data_nasterii=form.cleaned_data["data_nasterii"]
            ani,luni=calculeaza_varsta(data_nasterii)
            date = form.cleaned_data.copy()
            date.pop("data_nasterii")
            date["varsta"]=f"{ani} ani si {luni} luni"
            date["urgent"] = date["min_zile"] == date["tip_mesaj"].minim_zile_asteptare
            date["tip_mesaj"] = str(date["tip_mesaj"])
            date["departament"] = str(date["departament"])
            date.pop("email2")
            date["ip"] = request.ip
            date["data_ora"] = a._data.isoformat()

            mesaj = ""
            majuscula = False
            for caracter in date["mesaj"]:
                if caracter in ".!?":
                    majuscula = True
                elif caracter.isalpha() and majuscula:
                    caracter = caracter.upper()
                    majuscula = False
                mesaj += caracter
            paragrafe = []
            for linie in mesaj.splitlines():
                linie = " ".join(linie.split())
                if linie:
                    paragrafe.append("<p>" + escape(linie) + "</p>")
            date["mesaj"] = "\n".join(paragrafe)

            folder_mesaje = settings.BASE_DIR / "aplicatie_accesorii_pc" / "static" / "Mesaje_nerezolvate"
            for departament in Departament.objects.all():
                try:
                    (folder_mesaje / departament.denumire).mkdir(parents=True)
                except FileExistsError:
                    pass
                except OSError:
                    logger.critical("Folderul mesajelor nu este disponibil.")
                    return HttpResponse("Mesajele nu pot fi salvate momentan.", status=503)
            folder = folder_mesaje / date["departament"]
            timestamp = str(a._data.timestamp())

            for i in range(1, 4):
                camp = "imagine" + str(i)
                imagine = date[camp]
                if imagine:
                    nume_imagine = "imagine_" + timestamp + "_" + str(i) + Path(imagine.name).suffix
                    with open(folder / nume_imagine, "wb") as f:
                        f.write(imagine.read())
                    date[camp] = (Path("Mesaje_nerezolvate") / date["departament"] / nume_imagine).as_posix()
                else:
                    date[camp] = None

            nume_fisier = "mesaj_" + timestamp
            if date["urgent"]:
                nume_fisier += "_urgent"
            with open(folder / (nume_fisier + ".json"), "w", encoding="utf-8") as f:
                json.dump(date, f, ensure_ascii=False, indent=4)
            messages.success(request, "Mesajul a fost trimis.")
            return redirect("contact")
    else:
        form = ContactForm()
    return render(request, "aplicatie_accesorii_pc/contact.html", {"form" : form})

def mesaje(request):
    a=access(request)
    departament=request.GET.get("departament")
    data=request.GET.get("data", "")
    departamente=Departament.objects.all()
    if departament:
        departamente=departamente.filter(denumire=departament)
        if not departamente.exists():
            return HttpResponse("Departamentul nu exista.", status=400)
    if data:
        formate={1: "%Y", 2: "%Y-%m", 3: "%Y-%m-%d"}
        try:
            format_data=formate[len(data.split("-"))]
            data=datetime.strptime(data, format_data).strftime(format_data)
        except (KeyError, ValueError):
            return HttpResponse("Data trebuie sa fie valida si in format an, an-luna sau an-luna-zi.", status=400)

    folder_mesaje=settings.BASE_DIR / "aplicatie_accesorii_pc" / "static" / "Mesaje_nerezolvate"
    lista_mesaje=[]
    for departament in departamente:
        folder=folder_mesaje / departament.denumire
        for fisier in folder.glob("*.json"):
            try:
                with open(fisier, "r", encoding="utf-8") as f:
                    mesaj=json.load(f)
            except (OSError, ValueError):
                logger.error("Un fisier de mesaje nu poate fi citit.")
                continue
            if not data or mesaj["data_ora"].startswith(data):
                lista_mesaje.append(mesaj)
    return render(request, "aplicatie_accesorii_pc/mesaje.html", {"mesaje": lista_mesaje})


def cos_virtual(request):
    a=access(request)
    return render(request,"aplicatie_accesorii_pc/in_lucru.html")

def faq(request):
    a=access(request)
    return render(request,"aplicatie_accesorii_pc/in_lucru.html")

def termeni(request):
    a=access(request)
    return render(request,"aplicatie_accesorii_pc/in_lucru.html")

def accesare(request,id):
    a=access(request)
    for obiect in accesari:
        if obiect.id==int(id):
            return render(request,"aplicatie_accesorii_pc/accesare.html",{"obiect":str(obiect).replace('\n','<br>')})
    return render(request,"aplicatie_accesorii_pc/accesare.html",{"obiect":"Accesarea nu exista"})

def log(request):
    if not request.user.groups.filter(name="Administratori_site").exists():
        return interzis(request, mesaj_personalizat="Nu ai acces la aceasta pagina.")
    a=access(request)
    trimite_email(request)
    ultimele=a.parametri.get("ultimele")
    acces=a.parametri.get("accesari")
    tabel=a.parametri.get("tabel","")
    pagina=""
    mesaj=""
    frecventa={}
    for ac in accesari:
        pag=ac.pagina()
        if pag not in frecventa:
            frecventa[pag]=1
        else:
            frecventa[pag]+=1
    minim=min(frecventa, key=frecventa.get)
    maxim=max(frecventa, key=frecventa.get)
    mesaj=f"<p>Pagina cea mai putin accesata: {minim}</p>\n"
    mesaj+=f"<p>Pagina cea mai des accesata: {maxim}</p>\n"
    if ultimele==None:
        lista=accesari
    elif ultimele.isnumeric() and int(ultimele)!=0:
        ult=int(ultimele)
        if(ult>len(accesari)):
            lista=accesari
            mesaj+=f"<p>Exista doar {len(accesari)} accesari fata de {ult} accesari cerute</p>"
        else:
            lista=accesari[-ult:]
    else:
        return render(request,"aplicatie_accesorii_pc/log.html",{"pagina":"<p>Eroare: ultimele trebuie sa fie un numar intreg nenul</p>"})
    if "iduri" in a.parametri:
        iduri=[]
        for grup in a.parametri.getlist("iduri"):
            for id in grup.split(","):
                if not id.isdecimal():
                    return render(request,"aplicatie_accesorii_pc/log.html",{"pagina":"<p>Eroare: iduri trebuie sa contina numere intregi separate prin virgula</p>"})
                iduri.append(int(id))
        dubluri=a.parametri.get("dubluri","false")
        selectate=[]
        vazute=[]
        for id in iduri:
            if id in vazute and dubluri!="true":
                continue
            for obiect in lista:
                if obiect.id==id:
                    selectate.append(obiect)
                    vazute.append(id)
                    break
        lista=selectate
    permise=["id","url","pagina","data","parametri","ip"]
    if tabel=="tot":
        lista_tabel=permise
    else:
        lista_tabel=[coloana for coloana in tabel.split(",") if coloana in permise]
    if lista_tabel:
        pagina+="<table border=1>\n<tr>\n"
        for cap in lista_tabel:
            pagina+=f"<th>{cap}</th>\n"
        pagina+="</tr>\n"
        for obiect in lista:
            valori = {
                "id": obiect.id,
                "url": obiect.url(),
                "pagina": obiect.pagina(),
                "data": obiect.calculeaza_data(),
                "parametri": obiect.lista_parametri(),
                "ip": obiect.ip_client
            }
            pagina+="<tr>\n"
            for value in lista_tabel:
                pagina+=f"<td>{valori[value]}</td>\n"
            pagina+="</tr>\n"
        pagina+="</table>"
    else:    
        for obiect in lista:
            pagina+=f"<div>{str(obiect).replace('\n','<br>')}</div><br>"
    pagina+=mesaj
    if acces=="nr":
        pagina+=f"<div> Numar accesari: {len(accesari)}</div>"
    elif acces=="detalii":
        pagina+="<h2>Detalii accesari</h2><ul>"
        for obiect in lista:
            pagina+=f"<li>{obiect.calculeaza_data(format='%A, %#d %B %Y %H:%M:%S')}</li>"
        pagina+="</ul>"
    pagina+=f"<h2>Parametri</h2><p>Numar parametri: {len(a.parametri)}</p><ul>"
    for nume in a.parametri:
        pagina+=f"<li>{nume}</li>"
    pagina+="</ul>"
    return render(request,"aplicatie_accesorii_pc/log.html",{"pagina":pagina})

def register_view(request):
    a=access(request)
    if request.method == 'POST':  
        form = RegisterForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Te-ai inregsitrat cu succes! Te rugam sa te loghezi")
            return redirect('login')
        else:
            messages.warning(request, "Inregistrarea nu a avut loc, va rugam sa incercati din nou sau deschideti un ticket.")
    else:
        form = RegisterForm()
    return render(request, 'aplicatie_accesorii_pc/inregistrare.html', {'form': form})

def memoreaza_date_cont(request, user):
    request.session["date_utilizator"] = {
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "email": user.email,
        "telefon": user.telefon,
        "tara": user.tara,
        "localitate": user.localitate,
        "abonat_newsletter": user.abonat_newsletter,
        "data_inregistrarii": user.data_inregistrarii.isoformat()}        
    try:
        profil = Profil.objects.get(utilizator=user)
        request.session["date_profil"] = {
            "judet": profil.judet,
            "strada": profil.strada,
            "numar": profil.numar,
            "bloc": profil.bloc,
            "apartament": profil.apartament,
            "cod_postal": profil.cod_postal
        }
    except Profil.DoesNotExist:
        request.session["date_profil"] = None

def login_view(request):
    a=access(request)
    if request.method == 'POST':
        form = LoginForm(data=request.POST, request=request)
        if form.is_valid():
            user = form.get_user()
            if not user.blocat:
                login(request, user)
            else:
                messages.error(request, "Contul tau este blocat.")
                return redirect('index')
            if not form.cleaned_data.get('ramane_logat'):
                request.session.set_expiry(0)
            else:
                request.session.set_expiry(24*60*60)         
            memoreaza_date_cont(request, user)
            logger.info("Utilizatorul s-a autentificat cu succes.")
            messages.success(request, "Te-ai conectat cu succes!")
            return redirect('profil')
        else:
            messages.error(request, "Nume de utilizator sau parola incorecta")
    else:
        form = LoginForm()
    return render(request, 'aplicatie_accesorii_pc/login.html', {'form': form})

def logout_view(request):
    if request.user.is_authenticated and request.session.get("oferta_activata"):
        permisiune = Permission.objects.get(codename="vizualizeaza_oferta", content_type__app_label="aplicatie_accesorii_pc", content_type__model="produs")
        request.user.user_permissions.remove(permisiune)
    logout(request)
    messages.success(request, "Te-ai deconectat cu succes!")
    return redirect('index')

def profil(request):
    a=access(request)
    if not request.user.is_authenticated:
        messages.info(request, "Nu sunteti logat in cont.")
        return redirect("login")
    utilizator = request.session.get("date_utilizator")
    profil= None
    if request.session.get("date_profil"):
        profil = request.session.get("date_profil")
    return render(request, 'aplicatie_accesorii_pc/profil.html', {'utilizator': utilizator, 'profil': profil})

def schimba_parola(request):
    a=access(request)
    if not request.user.is_authenticated:
        return redirect("login")
    if request.method == 'POST':
        form = PasswordChangeForm(user=request.user, data=request.POST)
        if form.is_valid():
            form.save()
            update_session_auth_hash(request, request.user)
            messages.success(request, "Parola a fost schimbata cu succes!")
            return redirect('profil')
        else:
            messages.error(request, "Parola incorecta.")
    else:
        form = PasswordChangeForm(user=request.user)
    return render(request, 'aplicatie_accesorii_pc/schimba_parola.html', {'form': form})

def editare_date(request):
    a=access(request)
    if not request.user.is_authenticated:
        return redirect("login")
    if request.method == 'POST':
        form = EditareDateForm(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save()
            memoreaza_date_cont(request, user)
            messages.success(request, "Datele au fost editate cu succes!")
            return redirect('profil')
        else:
            messages.warning(request, "Editarea datelor nu a avut loc, va rugam sa incercati din nou sau deschideti un ticket.")
    else:
        form = EditareDateForm(instance=request.user)
    return render(request, 'aplicatie_accesorii_pc/editare_date.html', {'form': form})

def trimite_email(request):
    rezultat=send_mail(
        subject='Test Conectel',
        message='Hola, Conectel aici!',
        html_message='<h1>Hola</h1><p>Conectel aici!</p>',
        from_email='test.conectel@gmail.com',
        recipient_list=['djangogranatai@gmail.com'],
        fail_silently=True,
    )
    if not rezultat:
        logger.error("Trimiterea e-mailului a esuat.")
        messages.debug(request, "Serviciul de mailing nu functioneaza")
    else:
        messages.debug(request, "Serviciul de mailing functioneaza")

def interzis(request, titlu="", mesaj_personalizat="Nu este permis accesul la aceasta resursa."):
    a=access(request)
    request=forbidincrement(request)
    return HttpResponseForbidden(render(request, 'aplicatie_accesorii_pc/interzis.html', {
        "max": settings.N_MAX_403,
        "titlu": titlu,
        "mesaj_personalizat": mesaj_personalizat,
        }))