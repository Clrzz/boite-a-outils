# =============================================================
#  BOÎTE À OUTILS DE CRZ  -  version 3
# =============================================================
#  Lancer : double-clic sur ce fichier (.pyw = pas de console noire)
#           ou dans PowerShell :  python boite_a_outils.pyw
#
#  La fenêtre est faite avec "tkinter", la boîte à outils graphique
#  livrée avec Python (rien à installer).
#
#  Rien n'est supprimé ou déplacé sans que tu cliques "Oui".
#
#  COMMENT CE FICHIER EST RANGÉ (de haut en bas) :
#   1. Les réglages et les couleurs
#   2. La « logique » : nettoyer, lire les capteurs, trouver les jeux...
#      (des fonctions qui RENVOIENT un résultat, sans rien afficher)
#   3. Les briques d'affichage (cartes, boutons, onglets...)
#   4. La fenêtre et ses pages (classe BoiteAOutils)
#   5. Le petit serveur local pour le Stream Deck
#   6. Le démarrage, tout en bas
#
#  Tes réglages sont dans   C:\Users\<toi>\BoiteAOutils\reglages.json
# =============================================================

import base64
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
from collections import deque
import urllib.request
from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import tkinter.font
import ctypes

# Les commandes Windows (netstat, tasklist, powershell...) répondent dans l'encodage "OEM"
# de la console : sans ça, les accents font planter la lecture.
ENCODAGE = "oem" if sys.platform == "win32" else "utf-8"

# Le son de Windows (voir FilAudio plus bas) : ce réglage doit être posé avant tout le reste.
sys.coinit_flags = 0


# =============================================================
#  RÉGLAGES
#  Les valeurs par défaut sont ici. Celles que tu changes dans
#  l'onglet ⚙️ Réglages sont enregistrées dans un fichier JSON
#  (un format texte tout simple pour ranger des données).
# =============================================================

LOCALAPPDATA = os.environ.get("LOCALAPPDATA", "")
APPDATA = os.environ.get("APPDATA", "")
DOSSIER_APPLI = Path.home() / "BoiteAOutils"
FICHIER_REGLAGES = DOSSIER_APPLI / "reglages.json"

VERSION = "3.8.5"
# Les mises à jour sont publiées ici (dépôt GitHub public de Crz)
DEPOT_MAJ = "https://raw.githubusercontent.com/Clrzz/boite-a-outils/main/"

REGLAGES_DEFAUT = {
    "maj_auto": True,            # installe les mises à jour toute seule au démarrage
    "dossier_medal": r"D:\Medal",
    "jours_clips": 30,
    "dossier_a_ranger": str(Path.home() / "Downloads"),
    "alerte_gpu": 83,            # °C
    "alerte_cpu": 90,            # °C (un 13600KF supporte jusqu'à 100 °C)
    "apps_a_fermer": ["OneDrive.exe"],
    "mode_performances": True,   # plan d'alim Performances pendant les parties
    "fermer_vers_icone": True,   # la croix range la fenêtre près de l'horloge
    "demarrage_windows": False,
    "micro_nom": "",             # "" = le micro par défaut de Windows
    # --- nouveautés de la v3 ---
    "notifications": True,       # petites alertes Windows (surchauffe, disque plein, fin de partie...)
    "alerte_disque": 90,         # % de remplissage à partir duquel un disque est signalé
    "seuil_place": 10,           # Go récupérables à partir desquels « Tu peux libérer… » apparaît dans À faire
    "seuil_redemarrage": 7,      # jours sans vrai redémarrage avant de le conseiller dans À faire
    "auto_profil": False,        # changer de profil tout seul quand un jeu démarre / s'arrête
    "profil_en_jeu": "Jeu",
    "accent": "Cyan",            # couleur des boutons : Cyan, Rose, Violet ou Vert
    "mini_fenetre": False,       # petite fenêtre toujours visible avec les températures
    "mini_pos": None,
    "mini_en_jeu": True,         # la mini-fenêtre s'ouvre toute seule pendant une partie
    "mini_sauf": [],             # ... sauf dans ces jeux (morceau du nom, ex. « ARK »)
    "ping_mini": True,           # le ping (et d'où vient le lag) dans la mini-fenêtre
    "mini_opacite": "Discrète",  # Opaque, Normale, Discrète, Très discrète, Fond invisible
    "mini_taille": "Petite",     # Petite ou Normale
    "mini_sens": "En ligne",     # En ligne ou En colonne
    "lum_jour": 80, "lum_soir": 45, "lum_nuit": 15,   # % de luminosité des ambiances (touche Luminosité)
    "heure_mini": False,         # l'heure dans la mini-fenêtre (clic droit > Chiffres affichés)
    "mini_caches": [],           # chiffres masqués : cpu, gpu, charge, vram, ram, ping, partie
}
REGLAGES = dict(REGLAGES_DEFAUT)

# Jeux affichés si Steam n'est pas trouvé
JEUX_SECOURS = {
    "ARK Survival Evolved": 346110,
    "Valheim": 892970,
    "Arc Raiders": 1808500,
}


def charger_reglages():
    if FICHIER_REGLAGES.exists():
        try:
            REGLAGES.update(json.loads(FICHIER_REGLAGES.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass   # fichier abîmé : on garde les valeurs par défaut
    appliquer_reglages()


def enregistrer_reglages():
    DOSSIER_APPLI.mkdir(parents=True, exist_ok=True)
    FICHIER_REGLAGES.write_text(json.dumps(REGLAGES, indent=2, ensure_ascii=False), encoding="utf-8")
    appliquer_reglages()


def appliquer_reglages():
    """Recopie les réglages dans les variables utilisées par les outils.
    "global" permet de modifier une variable définie en dehors de la fonction."""
    global DOSSIER_MEDAL, JOURS_CLIPS, DOSSIER_A_RANGER, ALERTE_GPU, ALERTE_CPU
    global APPS_A_FERMER
    DOSSIER_MEDAL = Path(REGLAGES["dossier_medal"])
    JOURS_CLIPS = int(REGLAGES["jours_clips"])
    DOSSIER_A_RANGER = Path(REGLAGES["dossier_a_ranger"])
    ALERTE_GPU = int(REGLAGES["alerte_gpu"])
    ALERTE_CPU = int(REGLAGES["alerte_cpu"])
    APPS_A_FERMER = list(REGLAGES["apps_a_fermer"])


appliquer_reglages()


def installer_paquets(*paquets):
    """Installe des librairies avec pip, puis les rend utilisables tout de suite."""
    res = subprocess.run([sys.executable, "-m", "pip", "install", "--user", *paquets],
                         capture_output=True, text=True, encoding=ENCODAGE, errors="replace",
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if res.returncode != 0:
        return False
    import importlib
    import site
    dossier = site.getusersitepackages()
    if dossier not in sys.path:   # le dossier n'existait peut-être pas au lancement
        sys.path.append(dossier)
    importlib.invalidate_caches()
    return True


# --- Lancement au démarrage de Windows ---
# On dépose un petit script .vbs dans le dossier "Démarrage" de Windows :
# tout ce qui s'y trouve est lancé quand tu ouvres ta session.
LANCEUR_DEMARRAGE = Path(APPDATA) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "BoiteAOutils.vbs"


def regler_demarrage(actif):
    if actif:
        python = Path(sys.executable)
        pythonw = python.with_name("pythonw.exe")   # pythonw = Python sans console
        if pythonw.exists():
            python = pythonw
        script = Path(__file__).resolve()
        contenu = f'CreateObject("WScript.Shell").Run """{python}"" ""{script}"" --cache", 0\r\n'
        LANCEUR_DEMARRAGE.parent.mkdir(parents=True, exist_ok=True)
        LANCEUR_DEMARRAGE.write_text(contenu, encoding="mbcs" if os.name == "nt" else "utf-8")
    elif LANCEUR_DEMARRAGE.exists():
        LANCEUR_DEMARRAGE.unlink()


CATEGORIES = {
    "Images":      [".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"],
    "Videos":      [".mp4", ".mkv", ".mov", ".avi", ".webm"],
    "Musique":     [".mp3", ".wav", ".flac", ".ogg"],
    "Archives":    [".zip", ".rar", ".7z", ".tar", ".gz"],
    "Installeurs": [".exe", ".msi"],
    "Documents":   [".pdf", ".docx", ".doc", ".txt", ".xlsx", ".pptx", ".odt"],
    "Code":        [".py", ".js", ".lua", ".json", ".html", ".css"],
}

# Couleurs du thème sombre (codes hexadécimaux : #RRVVBB)
# Thème « Néon »
FOND = "#0b0c0e"       # fond de la fenêtre
MENU = "#0f1013"       # barre de menu à gauche
CARTE = "#131518"      # cartes
BORD = "#23262b"       # bordure des cartes
TEXTE = "#e8eaed"
GRIS = "#9aa0a8"
CYAN = "#00e5ff"
ROSE = "#ff2bd6"
VIOLET = "#8b5cff"
ACCENT = CYAN
VERT = "#3dffa2"
ORANGE = "#ffb648"
ROUGE = "#ff4d6d"
COULEURS_CLAIRES = (CYAN, VERT, ORANGE)   # sur ces couleurs, on écrit en foncé


def texte_sur(couleur):
    """Couleur du texte lisible sur un bouton de cette couleur."""
    return FOND if couleur in COULEURS_CLAIRES else "white"


def espacer(texte):
    """Petits titres : écrits normalement, juste avec une majuscule au début."""
    return texte[:1].upper() + texte[1:]


def melanger(c1, c2, t):
    """Couleur entre c1 et c2 (t=0 : c1, t=1 : c2)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b))


# =============================================================
#  LA "LOGIQUE" : les mêmes fonctions que la version console,
#  mais elles RENVOIENT des résultats au lieu de faire des print.
#  Séparer la logique de l'affichage, c'est une bonne habitude !
# =============================================================

def taille_lisible(octets):
    for unite in ["o", "Ko", "Mo", "Go"]:
        if octets < 1024:
            return f"{octets:.1f} {unite}".replace(".", ",")
        octets /= 1024
    return f"{octets:.1f} To".replace(".", ",")


def taille_dossier(dossier):
    total = 0
    for f in Path(dossier).rglob("*"):
        try:
            if f.is_file():
                total += f.stat().st_size
        except OSError:
            pass
    return total


def dossier_temp():
    return Path(os.environ.get("TEMP", "/tmp"))


def vieux_clips():
    """Liste des clips Medal plus vieux que JOURS_CLIPS."""
    if not DOSSIER_MEDAL.exists():
        return []
    limite = time.time() - JOURS_CLIPS * 24 * 3600
    clips = []
    for c in DOSSIER_MEDAL.rglob("*"):
        try:
            if c.is_file() and c.suffix.lower() in (".mp4", ".mkv") and c.stat().st_mtime < limite:
                clips.append(c)
        except OSError:
            pass
    return clips


def vider_dossier(dossier):
    """Supprime le CONTENU d'un dossier (pas le dossier lui-même)."""
    if not Path(dossier).exists():
        return
    for element in Path(dossier).iterdir():
        try:
            if element.is_dir():
                shutil.rmtree(element)
            else:
                element.unlink()
        except OSError:
            pass   # fichier utilisé par une appli : on le laisse


DOSSIER_MAJ_WINDOWS = Path(r"C:\Windows\SoftwareDistribution\Download")


def zones_nettoyage():
    """Une liste de dictionnaires : chaque zone = un truc qu'on peut nettoyer."""
    la, ad = Path(LOCALAPPDATA), Path(APPDATA)
    return [
        {"cle": "temp", "nom": "Fichiers temporaires de Windows", "coche": True,
         "dossiers": [dossier_temp()]},
        {"cle": "discord", "nom": "Cache de Discord (ferme Discord avant)", "coche": True,
         "dossiers": [ad / "discord" / d for d in ("Cache", "Code Cache", "GPUCache")]},
        {"cle": "nvidia", "nom": "Cache de shaders NVIDIA (petits lags au 1er lancement des jeux après)", "coche": False,
         "dossiers": [la / "NVIDIA" / "DXCache", la / "NVIDIA" / "GLCache"]},
        {"cle": "maj", "nom": "Fichiers de mises à jour Windows (Windows demandera l'accès admin)", "coche": False,
         "dossiers": [DOSSIER_MAJ_WINDOWS]},
        {"cle": "medal", "nom": f"Clips Medal de plus de {JOURS_CLIPS} jours", "coche": False,
         "dossiers": []},
    ]


def nettoyer_maj_windows():
    """Le dossier des mises à jour est protégé : on demande l'accès admin
    (la fenêtre bleue de Windows), puis on le vide."""
    import ctypes
    commande = f'/c net stop wuauserv & rd /s /q "{DOSSIER_MAJ_WINDOWS}" & net start wuauserv'
    retour = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", commande, None, 0)
    if retour <= 32:   # refusé ou erreur
        return False
    for _ in range(30):   # on attend jusqu'à 30 s que ce soit fini
        time.sleep(1)
        if not DOSSIER_MAJ_WINDOWS.exists() or not any(DOSSIER_MAJ_WINDOWS.iterdir()):
            break
    return True


def supprimer(fichiers):
    libere = 0
    for f in fichiers:
        try:
            poids = f.stat().st_size
            f.unlink()
            libere += poids
        except OSError:
            pass
    return libere


# Lecture du GPU directement par le pilote NVIDIA (nvml.dll) : sert de secours quand LibreHardwareMonitor ne répond pas.
# (On ne lance jamais d'autre programme en boucle : ça peut provoquer des petites saccades / mini freeze.)
_NVML = {"lib": None, "h": None, "ko": False}
_NVML_VERROU = threading.Lock()


def lire_gpu_nvml():
    import ctypes
    with _NVML_VERROU:
        if _NVML["ko"]:
            return None
        if _NVML["h"] is None:
            lib = None
            for chemin in ("nvml.dll", r"C:\Program Files\NVIDIA Corporation\NVSMI\nvml.dll"):
                try:
                    lib = ctypes.WinDLL(chemin)
                    break
                except (OSError, AttributeError):
                    pass
            h = ctypes.c_void_p()
            if lib is None or lib.nvmlInit_v2() != 0 or lib.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(h)) != 0:
                _NVML["ko"] = True
                return None
            _NVML["lib"], _NVML["h"] = lib, h
    lib, h = _NVML["lib"], _NVML["h"]

    class Utilisation(ctypes.Structure):
        _fields_ = [("gpu", ctypes.c_uint), ("memoire", ctypes.c_uint)]

    class Memoire(ctypes.Structure):
        _fields_ = [("total", ctypes.c_ulonglong), ("libre", ctypes.c_ulonglong), ("utilisee", ctypes.c_ulonglong)]

    temp, util, mem, watts = ctypes.c_uint(), Utilisation(), Memoire(), ctypes.c_uint()
    if (lib.nvmlDeviceGetTemperature(h, 0, ctypes.byref(temp)) != 0
            or lib.nvmlDeviceGetUtilizationRates(h, ctypes.byref(util)) != 0
            or lib.nvmlDeviceGetMemoryInfo(h, ctypes.byref(mem)) != 0):
        return None
    if lib.nvmlDeviceGetPowerUsage(h, ctypes.byref(watts)) != 0:
        watts.value = 0
    return temp.value, util.gpu, round(mem.utilisee / 1048576), watts.value / 1000


# --- LibreHardwareMonitor lu une seule fois par seconde, partagé par tous les capteurs ---
_LHM = {"quand": 0.0, "arbre": None}
_LHM_VERROU = threading.Lock()


def arbre_lhm():
    """Le contenu de http://127.0.0.1:8085/data.json (gardé 1 s pour ne pas le demander deux fois), ou None."""
    import urllib.request
    with _LHM_VERROU:
        if time.time() - _LHM["quand"] < 1.0:
            return _LHM["arbre"]
        try:
            _LHM["arbre"] = json.loads(urllib.request.urlopen("http://127.0.0.1:8085/data.json", timeout=1.5).read().decode("utf-8"))
        except Exception:
            _LHM["arbre"] = None
        _LHM["quand"] = time.time()
        return _LHM["arbre"]


def lire_gpu_lhm():
    """La carte graphique NVIDIA vue par LibreHardwareMonitor : (température, charge %, VRAM en Mo, watts) ou None.
    On la lit là en priorité : moins de programmes qui interrogent le pilote NVIDIA en même temps = moins de risques."""
    arbre = arbre_lhm()
    if not arbre:
        return None
    valeurs = {}

    def nombre(texte):
        trouve = re.match(r"\s*(-?[\d]+(?:[.,]\d+)?)\s*(\w*)", str(texte or ""))
        if not trouve:
            return None
        v = float(trouve.group(1).replace(",", "."))
        return v * 1024 if trouve.group(2).upper() == "GB" else v

    def parcourir(noeud, dans_gpu, groupe):
        image = str(noeud.get("ImageURL") or "").rsplit("/", 1)[-1].lower()
        enfants = noeud.get("Children") or []
        if enfants:
            if image in IMAGES_MATERIEL:
                dans_gpu = image == "nvidia.png"
            elif dans_gpu:
                groupe = str(noeud.get("Text") or "").lower()
            for enfant in enfants:
                parcourir(enfant, dans_gpu, groupe)
            return
        if not dans_gpu:
            return
        t, v = str(noeud.get("Text") or "").lower(), nombre(noeud.get("Value"))
        if v is None:
            return
        if groupe.startswith("temp") and t == "gpu core":
            valeurs.setdefault("temp", v)
        elif groupe.startswith("load") and t == "gpu core":
            valeurs.setdefault("charge", v)
        elif t == "gpu memory used":
            valeurs.setdefault("vram", v)
        elif groupe.startswith("power") and t == "gpu package":
            valeurs.setdefault("watts", v)

    parcourir(arbre, False, "")
    if "temp" not in valeurs or "charge" not in valeurs:
        return None
    return round(valeurs["temp"]), round(valeurs["charge"]), round(valeurs.get("vram", 0)), float(valeurs.get("watts", 0))


def lire_gpu():
    try:
        res = lire_gpu_lhm()
        if res:
            return res
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            res = lire_gpu_nvml()
            if res:
                return res
        except Exception:
            pass
    return None


# --- Les capteurs (CPU, disques, ventilateurs...) : LibreHardwareMonitor ---
# Il faut le lancer avec le serveur web activé : Options > Remote Web Server > Run (port 8085).
# Les images que LibreHardwareMonitor donne aux COMPOSANTS (les groupes ont d'autres images)
IMAGES_MATERIEL = {"cpu.png", "nvidia.png", "ati.png", "amd.png", "intel.png", "hdd.png", "ram.png",
                   "mainboard.png", "chip.png", "nic.png", "battery.png", "psu.png", "bigng.png"}


def lire_lhm():
    """Lit http://127.0.0.1:8085/data.json et renvoie la liste des capteurs
    [(composant, nom, type, valeur, unité), ...], ou None si LibreHardwareMonitor ne répond pas."""
    arbre = arbre_lhm()
    if arbre is None:
        return None

    def nombre(texte):
        trouve = re.match(r"\s*(-?[\d]+(?:[.,]\d+)?)", str(texte or ""))
        return float(trouve.group(1).replace(",", ".")) if trouve else None

    capteurs = []

    def parcourir(noeud, materiel, groupe):
        image = str(noeud.get("ImageURL") or "")
        texte = str(noeud.get("Text") or "")
        enfants = noeud.get("Children") or []
        if enfants:
            if image.rsplit("/", 1)[-1].lower() in IMAGES_MATERIEL:
                materiel = (image, texte)   # un composant : processeur, disque, carte graphique...
            elif materiel:
                groupe = texte              # un groupe : Temperatures, Load, Levels, Data...
            for enfant in enfants:
                parcourir(enfant, materiel, groupe)
            return
        valeur = nombre(noeud.get("Value"))
        if valeur is None or not materiel:
            return
        image_m, nom_m = materiel
        g, t = (groupe or "").lower(), texte.lower()
        if "cpu" in image_m:
            if g.startswith("temp") and t in ("cpu package", "core (tctl/tdie)"):
                capteurs.append(("CPU", "CPU Package", "temp", valeur, "°C"))
            elif g.startswith("temp") and t == "core average":
                secours_cpu.append(("CPU", "CPU Package", "temp", valeur, "°C"))
            elif g.startswith("load") and t == "cpu total":
                capteurs.append(("CPU", "Total CPU Usage", "usage", valeur, "%"))
        elif "hdd" in image_m:
            disque = "S.M.A.R.T.: " + nom_m
            if g.startswith("temp") and "temperature" in t and not capteurs_disque_temp.get(nom_m):
                capteurs_disque_temp[nom_m] = True
                capteurs.append((disque, "Drive Temperature", "temp", valeur, "°C"))
            elif t == "remaining life":
                capteurs.append((disque, "Drive Remaining Life", "autre", valeur, "%"))
            elif t == "percentage used":
                capteurs.append((disque, "Drive Remaining Life", "autre", max(0.0, 100 - valeur), "%"))
            elif t == "data written":
                capteurs.append((disque, "Total Host Writes", "autre", valeur, "GB"))
        # (v3) ventilateurs, températures en plus, puissance consommée
        if any(m in image_m for m in ("nvidia", "ati.", "intel.")):
            lieu = "Carte graphique"
        elif "mainboard" in image_m or "chip" in image_m:
            lieu = "Carte mère"
        elif "cpu" in image_m:
            lieu = "Processeur"
        elif "ram" in image_m:
            lieu = "Mémoire"
        else:
            return
        if g.startswith("fan") and lieu in ("Carte graphique", "Carte mère"):
            capteurs.append((lieu, texte, "fan", valeur, "RPM"))
        elif g.startswith("control") and lieu in ("Carte graphique", "Carte mère"):
            capteurs.append((lieu, texte, "commande", valeur, "%"))
        elif g.startswith("temp") and not t.startswith(("warning", "critical", "distance")):
            if lieu != "Processeur" or t in ("core max", "core average"):
                capteurs.append((lieu, texte, "temp_plus", valeur, "°C"))
        elif g.startswith("power") and t in ("cpu package", "gpu package"):
            capteurs.append((lieu, "Puissance", "watts", valeur, "W"))

    capteurs_disque_temp, secours_cpu = {}, []
    parcourir(arbre, None, None)
    if not any(c[0] == "CPU" and c[2] == "temp" for c in capteurs):
        capteurs += secours_cpu[:1]
    # un seul « CPU Package » (le premier trouvé)
    vus, uniques = set(), []
    for c in capteurs:
        if c[:2] in vus and c[0] == "CPU":
            continue
        vus.add(c[:2])
        uniques.append(c)
    return uniques or None


def lire_capteurs():
    """Tous les capteurs du PC, lus par LibreHardwareMonitor (None s'il ne répond pas)."""
    return lire_lhm()


def sorte_capteur(nom):
    """Les capteurs ont des noms en anglais ou en français : on ramène le nom à un mot-clé."""
    n = nom.lower()
    if n in ("cpu package", "cpu entier"):
        return "cpu_temp"
    if n in ("total cpu usage",) or n.startswith("utilisation totale du processeur"):
        return "cpu_usage"
    if n in ("drive temperature", "température du disque", "temperature du disque"):
        return "disque_temp"
    if n == "drive remaining life" or "vie restante" in n:
        return "vie"
    if n == "total host writes" or ("écritures" in n and "hôte" in n):
        return "ecrit"
    if n in ("drive failure", "drive warning") or "défaillance" in n or "avertissement du disque" in n:
        return "panne"
    return None

def lire_ram():
    """Renvoie (Go utilisés, Go total) grâce à une fonction de Windows."""
    try:
        import ctypes

        class Memoire(ctypes.Structure):
            _fields_ = [("taille", ctypes.c_ulong), ("charge", ctypes.c_ulong),
                        ("total", ctypes.c_ulonglong), ("libre", ctypes.c_ulonglong),
                        ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong),
                        ("c", ctypes.c_ulonglong), ("d", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong)]
        m = Memoire()
        m.taille = ctypes.sizeof(Memoire)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return (m.total - m.libre) / 1024**3, m.total / 1024**3
    except (ImportError, AttributeError, OSError):
        return None


def compteurs_reseau():
    """Octets reçus / envoyés depuis le démarrage (toutes cartes réseau confondues).
    On demande à la commande Windows "netstat -e"."""
    try:
        sortie = subprocess.run(["netstat", "-e"], capture_output=True, text=True, encoding=ENCODAGE, errors="replace", timeout=5,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    trouve = re.search(r"^\s*(?:Bytes|Octets)\s+(\d+)\s+(\d+)", sortie or "", re.MULTILINE)
    return (int(trouve.group(1)), int(trouve.group(2)), time.time()) if trouve else None


def debit(avant, apres):
    """Deux relevés de compteurs -> (download, upload) en Mbit/s."""
    if not avant or not apres or apres[2] <= avant[2]:
        return None
    def ecart(a, b):
        d = b - a
        return d + 2**32 if d < 0 else d   # le compteur de Windows repart parfois de 0
    secondes = apres[2] - avant[2]
    return (ecart(avant[0], apres[0]) * 8 / secondes / 1e6,
            ecart(avant[1], apres[1]) * 8 / secondes / 1e6)


def lire_tout():
    """Toutes les mesures d'un coup (appelée en arrière-plan toutes les 2 s)."""
    def essayer(fonction):   # si une mesure plante, les autres continuent
        try:
            return fonction()
        except Exception:
            return None
    resultat = {"gpu": essayer(lire_gpu), "ram": essayer(lire_ram), "cpu_temp": None, "cpu_usage": None,
                "disques": [], "reseau": essayer(compteurs_reseau), "ventilos": [], "temps": [], "watts": {}}
    capteurs = essayer(lire_capteurs)
    resultat["capteurs_ok"] = capteurs is not None
    commandes = {(c, n): v for c, n, type_, v, *_ in capteurs or [] if type_ == "commande"}
    for composant, nom, type_, valeur, *_ in capteurs or []:
        if type_ == "fan":   # un ventilateur : tours par minute + la vitesse demandée (en %) si on la connaît
            resultat["ventilos"].append({"ou": composant, "nom": nom, "rpm": valeur, "pct": commandes.get((composant, nom))})
        elif type_ == "temp_plus":
            resultat["temps"].append((composant, nom, valeur))
        elif type_ == "watts":
            resultat["watts"][composant] = valeur
    for composant, nom, type_, valeur, *_ in capteurs or []:
        if type_ == "temp" and sorte_capteur(nom) == "cpu_temp":
            resultat["cpu_temp"] = valeur
        elif type_ == "usage" and sorte_capteur(nom) == "cpu_usage":
            resultat["cpu_usage"] = valeur
        elif type_ == "temp" and sorte_capteur(nom) == "disque_temp":
            disque = composant.replace("S.M.A.R.T.: ", "").split("(")[0].strip()
            lettre = re.search(r"\(([A-Z]):", composant)   # le nom contient parfois « (C:) »
            resultat["disques"].append((disque, valeur, lettre.group(1) if lettre else None))
    return resultat


MODELES_LECTEURS = {}


def modeles_lecteurs():
    """{lettre: nom du disque} via PowerShell (une seule fois), pour relier les capteurs aux lettres."""
    if MODELES_LECTEURS or sys.platform != "win32":
        return MODELES_LECTEURS
    commande = ("Get-Partition | Where-Object DriveLetter | ForEach-Object { \"$($_.DriveLetter)|$((Get-Disk "
                "-Number $_.DiskNumber).FriendlyName)\" }")
    try:
        sortie = subprocess.run(["powershell", "-NoProfile", "-Command", commande], capture_output=True, text=True,
                                encoding=ENCODAGE, errors="replace", timeout=20,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.TimeoutExpired):
        return MODELES_LECTEURS
    for ligne in sortie.splitlines():
        if "|" in ligne:
            lettre, nom = ligne.strip().split("|", 1)
            MODELES_LECTEURS[lettre.strip().upper()] = nom.strip()
    return MODELES_LECTEURS


def lettre_du_disque(modele):
    """Trouve la lettre (C, D...) d'un disque à partir de son nom donné par les capteurs."""
    mots = {m for m in re.findall(r"[a-z0-9]{4,}", modele.lower())}
    meilleur, score = None, 0
    for lettre, nom in MODELES_LECTEURS.items():
        commun = len(mots & set(re.findall(r"[a-z0-9]{4,}", nom.lower())))
        if commun > score:
            meilleur, score = lettre, commun
    return meilleur


def lecteurs_fixes():
    """[(lettre, taille, libre), ...] pour chaque disque interne (C:, D:, E:...)."""
    lecteurs = []
    if sys.platform != "win32":
        u = shutil.disk_usage("/")
        return [("C", u.total, u.free)]
    modeles_lecteurs()
    masque = ctypes.windll.kernel32.GetLogicalDrives()
    for i in range(26):
        if masque & (1 << i):
            lettre = chr(65 + i)
            if ctypes.windll.kernel32.GetDriveTypeW(f"{lettre}:\\") == 3:   # 3 = disque fixe
                try:
                    u = shutil.disk_usage(f"{lettre}:\\")
                    lecteurs.append((lettre, u.total, u.free))
                except OSError:
                    pass
    return lecteurs


# =============================================================
#  ⬇ MISES À JOUR AUTOMATIQUES
# =============================================================
#  Le fichier version.json du dépôt dit quelle est la dernière version.
#  Si elle est plus récente, on télécharge le nouveau .pyw, on vérifie
#  qu'il est complet et sans faute, puis on remplace celui-ci et on redémarre.

def journal(texte):
    """Petit carnet de bord (~/BoiteAOutils/journal.txt) pour comprendre un problème après coup."""
    try:
        DOSSIER_APPLI.mkdir(parents=True, exist_ok=True)
        fichier = DOSSIER_APPLI / "journal.txt"
        if fichier.exists() and fichier.stat().st_size > 200_000:
            fichier.write_text("", encoding="utf-8")
        with open(fichier, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + f"[v{VERSION} pid {os.getpid()}] " + texte + "\n")
    except OSError:
        pass

FICHIER_EN_MARCHE = DOSSIER_APPLI / "en_marche.json"
FICHIER_ARRETS = DOSSIER_APPLI / "arrets.json"
_FICHIER_PLANTAGE = None   # doit rester ouvert tant que l'appli tourne


def surveiller_plantages():
    """Si Windows tue le programme d'un coup (plantage « natif »), Python n'a pas le temps d'écrire
    dans le journal. Le module faulthandler, lui, y arrive : il note dans plantage.txt ce que
    faisait chaque fil à ce moment-là. C'est ce fichier qu'on regarde pour comprendre."""
    global _FICHIER_PLANTAGE
    try:
        import faulthandler
        DOSSIER_APPLI.mkdir(parents=True, exist_ok=True)
        chemin = DOSSIER_APPLI / "plantage.txt"
        if chemin.exists() and chemin.stat().st_size > 300_000:   # trop gros : on ne garde que la fin
            chemin.write_bytes(chemin.read_bytes()[-100_000:])
        _FICHIER_PLANTAGE = open(chemin, "a", encoding="utf-8")
        _FICHIER_PLANTAGE.write(f"\n===== Démarrage v{VERSION} le {time.strftime('%Y-%m-%d %H:%M:%S')} (pid {os.getpid()}) =====\n")
        _FICHIER_PLANTAGE.flush()
        faulthandler.enable(file=_FICHIER_PLANTAGE, all_threads=True)
    except Exception as e:
        journal(f"Surveillance des plantages impossible : {e}")


def noter_demarrage():
    """Laisse un petit mot « je tourne ». S'il est encore là au démarrage suivant, c'est que la boîte
    s'est arrêtée sans passer par la sortie normale : on le note (journal + arrets.json)."""
    try:
        ancien = json.loads(FICHIER_EN_MARCHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        ancien = None
    if isinstance(ancien, dict):
        trace = False
        try:   # y a-t-il une trace de plantage écrite pendant cette session-là ?
            texte = (DOSSIER_APPLI / "plantage.txt").read_text(encoding="utf-8", errors="replace")
            trace = "exception" in texte.rsplit("===== Démarrage", 1)[-1]
        except OSError:
            pass
        journal(f"⚠ La session précédente (v{ancien.get('version')}, lancée le {ancien.get('debut')}) s'est arrêtée "
                "sans prévenir" + (" : détails dans plantage.txt" if trace else " (plantage, ou PC éteint d'un coup)"))
        try:
            arrets = json.loads(FICHIER_ARRETS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            arrets = []
        arrets.append({"debut": ancien.get("debut"), "vu": time.strftime("%Y-%m-%d %H:%M:%S"),
                       "version": ancien.get("version"), "trace": trace})
        try:
            FICHIER_ARRETS.write_text(json.dumps(arrets[-30:], indent=1), encoding="utf-8")
        except OSError:
            pass
    try:
        DOSSIER_APPLI.mkdir(parents=True, exist_ok=True)
        FICHIER_EN_MARCHE.write_text(json.dumps({"version": VERSION, "debut": time.strftime("%Y-%m-%d %H:%M:%S"),
                                                 "pid": os.getpid()}), encoding="utf-8")
    except OSError:
        pass


def noter_arret_propre():
    try:
        FICHIER_EN_MARCHE.unlink()
    except OSError:
        pass


def reparer_raccourci():
    """Si le raccourci « Boîte à outils » du Bureau pointe ailleurs (fichier déplacé), on le refait pointer ici."""
    if sys.platform != "win32":
        return
    ici = str(Path(__file__).resolve())
    lanceur = str(Path(sys.executable).with_name("pythonw.exe"))
    script = (
        "$b=[Environment]::GetFolderPath('Desktop');$l=Join-Path $b 'Boîte à outils.lnk';"
        "if(Test-Path -LiteralPath $l){$s=(New-Object -ComObject WScript.Shell).CreateShortcut($l);"
        f"$f='{ici}';$d=Split-Path $f;"
        "if($s.TargetPath -like '*.pyw'){if($s.TargetPath -ne $f){$s.TargetPath=$f;$s.WorkingDirectory=$d;$s.Save();'repare'}}"
        "elseif($s.Arguments.Trim([char]34) -ne $f){"
        f"if(-not (Test-Path -LiteralPath $s.TargetPath)){{$s.TargetPath='{lanceur}'}};"
        "$s.Arguments=[char]34+$f+[char]34;$s.WorkingDirectory=$d;$s.Save();'repare'}}"
    )
    try:
        res = subprocess.run(["powershell", "-NoProfile", "-EncodedCommand",
                              base64.b64encode(script.encode("utf-16-le")).decode()], capture_output=True, text=True,
                             encoding=ENCODAGE, errors="replace", timeout=20,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if "repare" in (res.stdout or ""):
            journal(f"Raccourci du Bureau réparé -> {ici}")
    except (OSError, subprocess.SubprocessError):
        pass

def numero_version(texte):
    return tuple(int(n) for n in re.findall(r"\d+", str(texte)))


def chercher_maj():
    """Renvoie les infos de la nouvelle version, ou None si on est à jour (ou hors ligne)."""
    try:
        requete = urllib.request.Request(DEPOT_MAJ + "version.json?t=" + str(int(time.time())),
                                         headers={"User-Agent": "BoiteAOutils", "Cache-Control": "no-cache"})
        infos = json.loads(urllib.request.urlopen(requete, timeout=10).read().decode("utf-8"))
    except Exception:
        return None
    return infos if numero_version(infos.get("version", "0")) > numero_version(VERSION) else None


def telecharger(nom):
    requete = urllib.request.Request(DEPOT_MAJ + nom + "?t=" + str(int(time.time())),
                                     headers={"User-Agent": "BoiteAOutils", "Cache-Control": "no-cache"})
    return urllib.request.urlopen(requete, timeout=60).read()


def installer_maj(infos):
    """Remplace ce fichier par la nouvelle version. Renvoie un message d'erreur, ou None si tout va bien."""
    code = telecharger("boite_a_outils.pyw")
    if infos.get("sha256") and hashlib.sha256(code).hexdigest() != infos["sha256"]:
        return "le fichier téléchargé est incomplet (réessaie plus tard)"
    try:
        compile(code.decode("utf-8"), "boite_a_outils.pyw", "exec")   # vérifie qu'il n'y a pas de faute
    except (SyntaxError, UnicodeDecodeError) as e:
        return f"la nouvelle version a un problème ({e})"
    ici = Path(__file__).resolve()
    DOSSIER_APPLI.mkdir(exist_ok=True)
    shutil.copy2(ici, DOSSIER_APPLI / (ici.name + ".ancienne"))   # copie de secours, rangée hors du Bureau
    vieille = ici.with_name(ici.name + ".ancienne")   # celle que les anciennes versions laissaient à côté du fichier
    if vieille.exists():
        try:
            vieille.unlink()
        except OSError:
            pass
    temporaire = ici.with_name(ici.name + ".nouvelle")
    temporaire.write_bytes(code)
    os.replace(temporaire, ici)
    # Le plugin Stream Deck, s'il a changé
    if infos.get("plugin") and numero_version(infos["plugin"]) > numero_version(REGLAGES.get("plugin_installe", "0")):
        try:
            fichier = DOSSIER_APPLI / "com.crz.capteurs.streamDeckPlugin"
            fichier.write_bytes(telecharger("com.crz.capteurs.streamDeckPlugin"))
            os.startfile(fichier)   # Stream Deck propose de l'installer
            REGLAGES["plugin_installe"] = infos["plugin"]
            enregistrer_reglages()
        except Exception:
            pass
    return None


# --- Jeux Steam installés ---
# Applis Steam qui tournent en fond mais ne sont pas des jeux
PAS_DES_JEUX = ("Crosshair X", "Wallpaper Engine", "Lossless Scaling", "Soundpad", "OBS", "Medal")
MOTS_EXCLUS = ("Steamworks", "Redistributable", "Proton", "Steam Linux Runtime", "SteamVR", "Dedicated Server", "SDK")


def jeux_steam():
    """Lit les fichiers de Steam pour trouver tes jeux installés : {nom: numéro}."""
    try:
        import winreg   # le "registre" de Windows, où Steam note son dossier
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as cle:
            steam = Path(winreg.QueryValueEx(cle, "SteamPath")[0])
    except (ImportError, OSError):
        return {}
    bibliotheques = {steam}   # un "set" : comme une liste, mais sans doublons
    vdf = steam / "steamapps" / "libraryfolders.vdf"   # la liste de tes dossiers de jeux (C:, E:...)
    if vdf.exists():
        for chemin in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8", errors="ignore")):
            bibliotheques.add(Path(chemin.replace("\\\\", "\\")))
    jeux = {}
    for dossier in bibliotheques:
        for fiche in (dossier / "steamapps").glob("appmanifest_*.acf"):
            texte = fiche.read_text(encoding="utf-8", errors="ignore")
            numero = re.search(r'"appid"\s+"(\d+)"', texte)
            nom = re.search(r'"name"\s+"([^"]+)"', texte)
            if numero and nom and not any(mot in nom.group(1) for mot in MOTS_EXCLUS):
                jeux[nom.group(1)] = int(numero.group(1))
    return dict(sorted(jeux.items(), key=lambda j: j[0].lower()))


# --- Plan d'alimentation ---
def plan_actif():
    """Renvoie l'identifiant (GUID) du plan d'alimentation actuel."""
    sortie = subprocess.run(["powercfg", "/getactivescheme"], capture_output=True, text=True, encoding=ENCODAGE, errors="replace",
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    trouve = re.search(r"[0-9a-fA-F-]{36}", sortie)
    return trouve.group(0) if trouve else None


def activer_plan(plan):
    """SCHEME_MIN = le plan "Performances élevées" de Windows."""
    res = subprocess.run(["powercfg", "/setactive", plan], capture_output=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return res.returncode == 0


def chemins_applis(noms):
    """Pour chaque appli ouverte de la liste : {nom.exe: chemin}, pour pouvoir la relancer."""
    noms = [n[:-4] if n.lower().endswith(".exe") else n for n in noms]
    noms = [n for n in noms if re.fullmatch(r"[\w .-]+", n)]   # sécurité : que des noms simples
    if not noms:
        return {}
    commande = ("Get-Process -Name " + ",".join(f"'{n}'" for n in noms) +
                " -ErrorAction SilentlyContinue | ForEach-Object { $_.Name + '|' + $_.Path }")
    sortie = subprocess.run(["powershell", "-NoProfile", "-Command", commande], capture_output=True, text=True, encoding=ENCODAGE, errors="replace",
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    chemins = {}
    for ligne in sortie.splitlines():
        if "|" in ligne:
            nom, chemin = ligne.split("|", 1)
            if chemin.strip():
                chemins[nom.strip() + ".exe"] = chemin.strip()
    return chemins


# --- Quel jeu tourne en ce moment ? ---
# Jeux hors Steam : début du nom du programme -> nom affiché
AUTRES_JEUX = {
    "fivem": "FiveM (GTA RP)",
    "javaw": "Minecraft",
    "gta5": "GTA V",
}


def jeu_steam_en_cours():
    """Steam note dans le registre le numéro du jeu lancé (0 = aucun)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as cle:
            return int(winreg.QueryValueEx(cle, "RunningAppID")[0])
    except (ImportError, OSError, ValueError):
        return 0


def programmes_ouverts():
    """Noms (en minuscules) des programmes ouverts, via la commande "tasklist"."""
    try:
        sortie = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, encoding=ENCODAGE, errors="replace", timeout=10,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [ligne.split('","')[0].strip('"').lower() for ligne in sortie.splitlines() if ligne]


def jeu_en_cours(jeux_connus):
    """Renvoie le nom du jeu lancé, ou None. jeux_connus = {nom: numéro Steam}."""
    numero = jeu_steam_en_cours()
    if numero:
        nom = next((nom for nom, n in jeux_connus.items() if n == numero), None)
        if not (nom and any(mot.lower() in nom.lower() for mot in PAS_DES_JEUX)):
            return nom or f"Jeu Steam n°{numero}"
    for programme in programmes_ouverts():
        for debut, nom in AUTRES_JEUX.items():
            if programme.startswith(debut):
                return nom
    return None


FICHIER_TEMPS = DOSSIER_APPLI / "temps_de_jeu.json"


def charger_temps():
    """{"2026-11-09": {"Valheim": 3600, ...}, ...} en secondes."""
    try:
        temps = json.loads(FICHIER_TEMPS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    for jour in temps.values():   # on retire les applis qui ne sont pas des jeux (Crosshair X...)
        for jeu in [j for j in jour if any(mot.lower() in j.lower() for mot in PAS_DES_JEUX)]:
            del jour[jeu]
    return temps


def duree_lisible(secondes):
    heures, minutes = divmod(int(secondes) // 60, 60)
    return f"{heures} h {minutes:02d}" if heures else f"{minutes} min"


# --- Mises à jour ---
def version_pilote_nvidia():
    try:
        return subprocess.run(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
                              capture_output=True, text=True, encoding=ENCODAGE, errors="replace", timeout=5,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip() or None
    except (OSError, subprocess.TimeoutExpired):
        return None


PAGE_PILOTES_NVIDIA = "https://www.nvidia.com/fr-fr/drivers/"


def dernier_pilote_nvidia():
    """Demande au site de NVIDIA la dernière version "Game Ready".
    Le même pilote sert à toutes les RTX récentes, donc on pose la question pour une RTX 30/40."""
    url = ("https://gfwsl.geforce.com/services_toolkit/services/com/nvidia/services/AjaxDriverService.php"
           "?func=DriverManualLookup&psid=120&pfid=929&osID=57&languageCode=1036&beta=0&isWHQL=1"
           "&dltype=-1&dch=1&upCRD=0&qnf=0&sort1=0&numberOfResults=1")
    requete = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    donnees = json.loads(urllib.request.urlopen(requete, timeout=15).read().decode("utf-8", errors="ignore"))
    infos = donnees["IDS"][0]["downloadInfo"]
    return infos["Version"], urllib.request.unquote(infos.get("DownloadURL", "")) or PAGE_PILOTES_NVIDIA


def applis_a_mettre_a_jour():
    """Demande à winget (le gestionnaire d'applis de Windows) ce qui a une mise à jour.
    Renvoie une liste de dictionnaires {nom, id, version, dispo}."""
    sortie = subprocess.run(["winget", "upgrade", "--accept-source-agreements", "--disable-interactivity"],
                            capture_output=True, timeout=120,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    lignes = [l.split("\r")[-1] for l in sortie.decode("utf-8", errors="ignore").splitlines()]
    return lire_tableau_winget(lignes)


def lire_tableau_winget(lignes):
    """winget affiche un tableau : on repère la position des colonnes grâce à la ligne de titres."""
    for i, ligne in enumerate(lignes):
        if set(ligne.strip()) == {"-"} and i > 0:
            titres = lignes[i - 1]
            debuts = [m.start() for m in re.finditer(r"\S+", titres)]
            if len(debuts) < 4:
                return []
            applis = []
            for l in lignes[i + 1:]:
                if not l.strip() or len(l) < debuts[3]:
                    break   # fin du tableau
                cases = [l[debuts[k]:debuts[k + 1] if k + 1 < len(debuts) else None].strip() for k in range(len(debuts))]
                if cases[1] and cases[3]:
                    applis.append({"nom": cases[0], "id": cases[1], "version": cases[2], "dispo": cases[3]})
            return applis
    return []


def mettre_a_jour(identifiant):
    res = subprocess.run(["winget", "upgrade", "--id", identifiant, "--exact", "--silent",
                          "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"],
                         capture_output=True, timeout=900,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return res.returncode == 0


# --- Autres pilotes (Windows Update) et BIOS ---
PAGE_MSI = "https://www.msi.com/Motherboard/PRO-B760-P-DDR4-II/support"


def pilotes_windows_update():
    """Demande à Windows Update quels pilotes sont disponibles mais pas installés.
    (Pas besoin d'être admin pour CHERCHER, seulement pour installer.)"""
    commande = ("$r = (New-Object -ComObject Microsoft.Update.Session).CreateUpdateSearcher()"
                ".Search(\"IsInstalled=0 and Type='Driver'\"); "
                "$r.Updates | ForEach-Object { $_.Title }")
    res = subprocess.run(["powershell", "-NoProfile", "-Command", commande], capture_output=True, text=True, encoding=ENCODAGE, errors="replace",
                         timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if res.returncode != 0:
        raise OSError(res.stderr.strip()[:200] or "Windows Update ne répond pas")
    return [ligne.strip() for ligne in res.stdout.splitlines() if ligne.strip()]


def version_bios():
    """Version et date du BIOS, lues dans le registre (pas besoin d'être admin)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS") as cle:
            version = winreg.QueryValueEx(cle, "BIOSVersion")[0]
            date = winreg.QueryValueEx(cle, "BIOSReleaseDate")[0]
            return version, date
    except (ImportError, OSError):
        return None


# --- Santé des disques ---
def etat_disques():
    """Infos de Windows (sans droits admin) + infos SMART de LibreHardwareMonitor si dispo."""
    commande = ("Get-PhysicalDisk | Select-Object FriendlyName,MediaType,HealthStatus,Size | "
                "ConvertTo-Json -Compress")
    sortie = subprocess.run(["powershell", "-NoProfile", "-Command", commande], capture_output=True, text=True, encoding=ENCODAGE, errors="replace",
                            timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
    try:
        brut = json.loads(sortie) if sortie else []
    except ValueError:
        brut = []
    if isinstance(brut, dict):   # un seul disque : PowerShell ne renvoie pas une liste
        brut = [brut]
    disques = []
    for d in brut:
        disques.append({
            "nom": (d.get("FriendlyName") or "Disque").strip(),
            "type": {3: "HDD", 4: "SSD"}.get(d.get("MediaType"), str(d.get("MediaType") or "")),
            "sante": {0: "Healthy", 1: "Warning", 2: "Unhealthy"}.get(d.get("HealthStatus"), d.get("HealthStatus")),
            "taille": d.get("Size") or 0,
            "vie": None, "temp": None, "ecrit": None, "panne": False,
        })
    # LibreHardwareMonitor : durée de vie restante, température, données écrites
    for composant, nom, type_, valeur, *reste in lire_capteurs() or []:
        if not composant.startswith("S.M.A.R.T."):
            continue
        modele = composant.replace("S.M.A.R.T.: ", "").split("(")[0].strip().lower()
        cible = next((d for d in disques if modele and (modele in d["nom"].lower() or d["nom"].lower() in modele)), None)
        if cible is None:
            continue
        sorte = sorte_capteur(nom)
        if sorte == "vie":
            cible["vie"] = valeur
        elif sorte == "disque_temp":
            cible["temp"] = valeur
        elif sorte == "ecrit":
            cible["ecrit"] = (valeur, reste[0] if reste else "")
        elif sorte == "panne" and valeur:
            cible["panne"] = True
    return disques


def categorie_de(fichier):
    for categorie, extensions in CATEGORIES.items():
        if fichier.suffix.lower() in extensions:
            return categorie
    return "Autres"


def plan_rangement():
    """Renvoie {catégorie: [fichiers]} pour le dossier à ranger."""
    plan = {}
    if DOSSIER_A_RANGER.exists():
        for f in DOSSIER_A_RANGER.iterdir():
            if f.is_file():
                plan.setdefault(categorie_de(f), []).append(f)
    return plan


def ranger(plan):
    deplaces = 0
    for categorie, liste in plan.items():
        dossier = DOSSIER_A_RANGER / categorie
        dossier.mkdir(exist_ok=True)
        for f in liste:
            cible = dossier / f.name
            n = 1
            while cible.exists():
                cible = dossier / f"{f.stem} ({n}){f.suffix}"
                n += 1
            try:
                shutil.move(str(f), str(cible))
                deplaces += 1
            except OSError:
                pass
    return deplaces


# =============================================================
#  LA FENÊTRE
#  Une "classe" regroupe des données et des fonctions qui vont
#  ensemble. Ici : tout ce qui concerne notre fenêtre.
#  (On verra les classes en détail plus tard, pas de panique.)
# =============================================================

def rectangle_arrondi(canvas, x1, y1, x2, y2, r, **options):
    """Dessine un rectangle à coins arrondis (tkinter n'en a pas : on fait un polygone lissé)."""
    points = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
              x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(points, smooth=True, **options)


class Carte(tk.Frame):
    """Une carte à coins arrondis.
    Astuce : un Canvas derrière dessine le fond arrondi, et le vrai cadre (self)
    est posé dessus avec une petite marge. On s'en sert comme un Frame normal."""

    RAYON = 14
    MARGE = 6

    def __init__(self, parent, couleur=CARTE, padx=16, pady=12, bordure=BORD):
        fond_parent = parent.cget("bg")
        self.exterieur = tk.Frame(parent, bg=fond_parent)
        self.fond = tk.Canvas(self.exterieur, bg=fond_parent, highlightthickness=0, bd=0)
        self.fond.place(x=0, y=0, relwidth=1, relheight=1)
        super().__init__(self.exterieur, bg=couleur,
                         padx=max(0, padx - self.MARGE), pady=max(0, pady - self.MARGE))
        tk.Frame.pack(self, fill="both", expand=True, padx=self.MARGE, pady=self.MARGE)
        self.couleur, self.bordure = couleur, bordure
        self.fond.bind("<Configure>", self.dessiner)

    def dessiner(self, _evt=None):
        c = self.fond
        c.delete("all")
        l, h = c.winfo_width(), c.winfo_height()
        if l > 4 and h > 4:
            rectangle_arrondi(c, 1, 1, l - 2, h - 2, self.RAYON, fill=self.couleur, outline=self.bordure)

    # Placer la carte = placer le cadre extérieur
    def pack(self, **kw): self.exterieur.pack(**kw)
    pack_configure = pack
    def pack_forget(self): self.exterieur.pack_forget()
    def grid(self, **kw): self.exterieur.grid(**kw)
    grid_configure = grid
    def place(self, **kw): self.exterieur.place(**kw)
    def destroy(self):
        ext = self.exterieur
        super().destroy()
        ext.destroy()


# =============================================================
#  📊 RAPPORT DE LA SEMAINE  -  statistiques au jour le jour
# =============================================================

FICHIER_STATS = DOSSIER_APPLI / "stats.json"


def charger_json(fichier, defaut):
    try:
        return json.loads(Path(fichier).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaut


def ecrire_json(fichier, donnees):
    try:
        DOSSIER_APPLI.mkdir(parents=True, exist_ok=True)
        Path(fichier).write_text(json.dumps(donnees, indent=1, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def jours_semaine(decalage=0):
    """Les 7 dates (lundi -> dimanche) de la semaine. decalage=-1 : semaine dernière."""
    aujourd_hui = time.time()
    lundi = aujourd_hui - time.localtime(aujourd_hui).tm_wday * 86400 + decalage * 7 * 86400
    return [time.strftime("%Y-%m-%d", time.localtime(lundi + i * 86400)) for i in range(7)]


def bilan_semaine(stats, temps, decalage=0):
    jours = jours_semaine(decalage)
    par_jeu = {}
    for j in jours:
        for jeu, sec in temps.get(j, {}).items():
            par_jeu[jeu] = par_jeu.get(jeu, 0) + sec
    valeurs = lambda cle: [stats.get(j, {}).get(cle, 0) for j in jours]
    return {
        "jours": jours,
        "jeu_total": sum(par_jeu.values()),
        "top": sorted(par_jeu.items(), key=lambda x: x[1], reverse=True)[:3],
        "cpu_max": max(valeurs("cpu_max")),
        "gpu_max": max(valeurs("gpu_max")),
        "nettoye": sum(valeurs("nettoye")),
        "maj": sum(valeurs("maj")),
    }


# =============================================================
#  🎛 PROFILS  -  Jeu / Travail / Silence en un clic
# =============================================================

PROFILS_DEFAUT = {
    "Jeu":     {"icone": "🎮", "plan": "SCHEME_MIN", "fermer": ["OneDrive.exe"], "ouvrir": ["Discord", "steam://open/main"], "volume": None},
    "Travail": {"icone": "💼", "plan": "SCHEME_BALANCED", "fermer": [], "ouvrir": [], "volume": None},
    "Silence": {"icone": "🌙", "plan": "SCHEME_MAX", "fermer": ["Steam.exe"], "ouvrir": [], "volume": None},
}
NOMS_PLANS = {"SCHEME_MIN": "Performances", "SCHEME_BALANCED": "Utilisation normale", "SCHEME_MAX": "Économie d'énergie"}
REGLAGES_DEFAUT["profils"] = PROFILS_DEFAUT
REGLAGES.setdefault("profils", json.loads(json.dumps(PROFILS_DEFAUT)))
if not REGLAGES.get("profils_sans_volume"):   # v2.0.7 : les profils ne touchent plus au son du casque (demande de Crz)
    for _p in REGLAGES["profils"].values():
        _p["volume"] = None
    REGLAGES["profils_sans_volume"] = True


def appliquer_profil(nom, ouvrir=True):
    """Fait tout le travail d'un profil. Renvoie un petit compte rendu.
    ouvrir=False : on n'ouvre aucune appli (utile quand le profil se met tout seul au lancement d'un jeu)."""
    p = REGLAGES["profils"][nom]
    fait = []
    if p.get("plan") and activer_plan(p["plan"]):
        fait.append(f"plan {NOMS_PLANS.get(p['plan'], p['plan'])}")
    for exe in p.get("fermer", []):
        res = subprocess.run(["taskkill", "/IM", exe, "/F"], capture_output=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if res.returncode == 0:
            fait.append(f"{exe} fermé")
    for appli in (p.get("ouvrir", []) if ouvrir else []):
        try:
            if appli.lower() == "discord":
                subprocess.Popen([str(Path(LOCALAPPDATA) / "Discord" / "Update.exe"), "--processStart", "Discord.exe"])
            else:
                os.startfile(appli)
            fait.append(f"{appli} ouvert")
        except OSError:
            pass
    REGLAGES["profil_actif"] = nom
    enregistrer_reglages()
    return fait


# =============================================================
#  🎵 MUSIQUE + 🎙️ MICRO
# =============================================================
#  La musique : on « appuie » sur les touches multimédia du clavier
#  (celles que Spotify, YouTube... écoutent toutes).
#  Le micro : on passe par pycaw, une librairie qui parle au son de Windows.

TOUCHES_MEDIA = {"playpause": 0xB3, "suivant": 0xB0, "precedent": 0xB1, "volplus": 0xAF, "volmoins": 0xAE}


def touche_media(action):
    import ctypes
    touche = TOUCHES_MEDIA.get(action)
    if touche is None:
        return False
    repetitions = 3 if action.startswith("vol") else 1   # 3 crans = 6 % de volume
    for _ in range(repetitions):
        ctypes.windll.user32.keybd_event(touche, 0, 0, 0)
        ctypes.windll.user32.keybd_event(touche, 0, 2, 0)   # 2 = touche relâchée
    return True


def musique_en_cours():
    """Le titre de la fenêtre de Spotify, c'est « Artiste - Titre » (ou « Spotify » en pause)."""
    try:
        sortie = subprocess.run(["tasklist", "/v", "/fo", "csv", "/nh", "/fi", "imagename eq Spotify.exe"],
                                capture_output=True, text=True, encoding=ENCODAGE, errors="replace", timeout=10,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    for ligne in sortie.splitlines():
        titre = ligne.rsplit('","', 1)[-1].strip('"')   # dernière colonne = titre de la fenêtre
        if " - " in titre:
            return titre
    return None


def lister_micros():
    """Noms des micros (périphériques d'enregistrement) actifs : [(nom, id), ...]."""
    return AUDIO.demander(_son_lister, defaut=[]) or []


# -------------------------------------------------------------
#  LE SON DE WINDOWS : UN SEUL FIL LUI PARLE
# -------------------------------------------------------------
#  Windows range le son derrière une technologie appelée « COM ». Elle
#  est très stricte : si plusieurs « fils » (threads) lui parlent chacun
#  leur tour puis disparaissent, elle peut faire planter le programme
#  d'un coup, sans message. C'est ce qui fermait la boîte à outils.
#  Maintenant : UN fil, créé une fois, qui reste là. Tout le monde lui
#  demande poliment (AUDIO.demander) et attend sa réponse.

class FilAudio:
    def __init__(self):
        self.taches = queue.Queue()
        self.fil = None
        self.verrou = threading.Lock()

    def demander(self, fonction, *args, attente=8, defaut=None):
        """Fait tourner fonction(*args) dans le fil du son et renvoie sa réponse (`defaut` si ça rate ou traîne)."""
        if threading.current_thread() is self.fil:
            return fonction(*args)
        with self.verrou:
            if self.fil is None or not self.fil.is_alive():
                self.fil = threading.Thread(target=self.boucle, name="son", daemon=True)
                self.fil.start()
        if self.taches.qsize() >= 5:   # le fil est occupé : on n'empile pas les demandes
            return defaut
        boite = {"fini": threading.Event(), "res": defaut}
        self.taches.put((fonction, args, boite))
        boite["fini"].wait(attente)
        return boite["res"]

    def boucle(self):
        while True:
            fonction, args, boite = self.taches.get()
            try:
                boite["res"] = fonction(*args)
            except ImportError:
                pass   # pycaw pas installé : le bouton Micro proposera de l'installer
            except Exception as e:
                _son_oublier()   # micro débranché, casque éteint... : on repartira de zéro
                if time.time() - SON["derniere_erreur"] > 600:   # une ligne toutes les 10 min au maximum
                    SON["derniere_erreur"] = time.time()
                    journal(f"Son : {type(e).__name__} {e}")
            finally:
                boite["fini"].set()


AUDIO = FilAudio()
# Ce que le fil du son garde sous la main (lui seul y touche)
SON = {"pret": False, "enum": None, "id": None, "volume": None, "niveau": None, "appareil": None,
       "verifie": 0.0, "ids": {}, "derniere_erreur": 0.0}
MICRO_SILENCE = {"depuis": None, "vu_son": False}   # pour deviner une coupure faite avec le bouton du casque


def _son_oublier():
    for cle in ("id", "volume", "niveau", "appareil"):
        SON[cle] = None
    SON["verifie"] = 0.0


def _son_enumerateur():
    """(fil du son) L'objet Windows qui connaît tous les périphériques audio. Créé une seule fois."""
    import comtypes
    if not SON["pret"]:
        try:
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except OSError:
            pass   # déjà prêt dans ce fil
        SON["pret"] = True
    if SON["enum"] is None:
        from pycaw.pycaw import AudioUtilities
        SON["enum"] = AudioUtilities.GetDeviceEnumerator()
    return SON["enum"]


def _son_lister():
    """(fil du son) Les micros branchés : [(nom, id), ...]."""
    import comtypes
    from pycaw.pycaw import PROPERTYKEY
    cle_nom = PROPERTYKEY()   # la « case » où Windows range le nom affiché d'un périphérique
    cle_nom.fmtid = comtypes.GUID("{a45c254e-df1c-4efd-8020-67d146a850e0}")
    cle_nom.pid = 14
    collection = _son_enumerateur().EnumAudioEndpoints(1, 1)   # 1 = enregistrement, 1 = actifs seulement
    micros = []
    for i in range(collection.GetCount()):
        try:
            appareil = collection.Item(i)
            ident = appareil.GetId()
            valeur = appareil.OpenPropertyStore(0).GetValue(cle_nom)   # 0 = lecture seule
            nom = valeur.GetValue()
            valeur.clear()
            if ident and isinstance(nom, str) and nom:
                micros.append((nom, ident))
        except Exception:
            pass
    SON["ids"] = dict(micros)
    return sorted(micros)


def _son_brancher():
    """(fil du son) Prépare le réglage de volume et le niveau sonore du micro choisi. On les garde ensuite
    sous la main : on revérifie juste toutes les 15 s que le micro est toujours le même."""
    if SON["volume"] is not None and time.time() - SON["verifie"] < 15:
        return
    import comtypes
    from pycaw.pycaw import IAudioEndpointVolume, IAudioMeterInformation
    enumerateur = _son_enumerateur()
    appareil = None
    choisi = REGLAGES.get("micro_nom")
    if choisi:   # un micro précis choisi dans les Réglages
        if choisi not in SON["ids"]:
            _son_lister()
        if choisi in SON["ids"]:
            try:
                appareil = enumerateur.GetDevice(SON["ids"][choisi])
            except Exception:
                SON["ids"] = {}
    if appareil is None:
        appareil = enumerateur.GetDefaultAudioEndpoint(1, 1)   # 1 = enregistrement, 1 = multimédia
    ident = appareil.GetId()
    SON["verifie"] = time.time()
    if SON["volume"] is not None and ident == SON["id"]:
        return   # toujours le même micro : on garde tout
    # QueryInterface = la façon propre de demander « la partie volume » de l'appareil
    # (avant, un raccourci appelé cast() libérait le même objet deux fois : c'était LE plantage)
    volume = appareil.Activate(IAudioEndpointVolume._iid_, comtypes.CLSCTX_ALL, None).QueryInterface(IAudioEndpointVolume)
    try:
        niveau = appareil.Activate(IAudioMeterInformation._iid_, comtypes.CLSCTX_ALL, None).QueryInterface(IAudioMeterInformation)
    except Exception:
        niveau = None
    SON.update(id=ident, volume=volume, niveau=niveau, appareil=appareil)
    MICRO_SILENCE.update(depuis=None, vu_son=False)


def _son_capture_active():
    """(fil du son) Une appli écoute-t-elle le micro en ce moment (Discord en vocal, un jeu...) ?
    Si personne n'écoute, Windows donne un niveau de 0 même micro ouvert. None = impossible à savoir."""
    try:
        import comtypes
        from pycaw.pycaw import IAudioSessionManager2
        gestion = SON["appareil"].Activate(IAudioSessionManager2._iid_, comtypes.CLSCTX_ALL, None).QueryInterface(IAudioSessionManager2)
        sessions = gestion.GetSessionEnumerator()
        for i in range(sessions.GetCount()):
            if sessions.GetSession(i).GetState() == 1:   # 1 = en train de tourner
                return True
        return False
    except Exception:
        return None


def _son_coupe_par_le_casque():
    """(fil du son) Le casque HyperX coupe le micro sans prévenir Windows : on le devine quand le micro
    donne 0 pile pendant 2,5 s alors qu'une appli l'écoute."""
    niveau = SON["niveau"]
    if niveau is None:
        return False
    crete = 0.0
    for _ in range(8):   # ~0,15 s d'écoute
        crete = max(crete, niveau.GetPeakValue())
        time.sleep(0.02)
    if crete > 0:
        MICRO_SILENCE["vu_son"] = True
        MICRO_SILENCE["depuis"] = None
        return False
    MICRO_SILENCE["depuis"] = MICRO_SILENCE["depuis"] or time.time()
    if not MICRO_SILENCE["vu_son"] or time.time() - MICRO_SILENCE["depuis"] < 2.5:
        return False
    return _son_capture_active() is not False


def _son_micro(action):
    """(fil du son) Le vrai travail de micro()."""
    _son_brancher()
    v = SON["volume"]
    if v is None:
        return None
    # Certains casques sans fil (HyperX...) ignorent le « muet » de Windows : on se fie au VOLUME du micro.
    # Couper = volume à 0 (+ muet), réactiver = on remet le volume d'avant (et on enlève le muet).
    volume = v.GetMasterVolumeLevelScalar()
    coupe = volume < 0.01
    casque = False
    if not coupe:
        casque = coupe = _son_coupe_par_le_casque()
    if action in ("basculer", "couper", "activer"):
        coupe = {"basculer": not coupe, "couper": True, "activer": False}[action]
        if coupe:
            REGLAGES["volume_micro_avant"] = round(volume, 3) if volume >= 0.01 else REGLAGES.get("volume_micro_avant", 1.0)
            enregistrer_reglages()
            v.SetMasterVolumeLevelScalar(0.0, None)
            v.SetMute(1, None)
        else:
            if casque:   # coupé avec le bouton du casque : muet puis plus muet, pour que le pilote HyperX le réactive aussi
                v.SetMute(1, None)
                time.sleep(0.3)
            v.SetMute(0, None)
            v.SetMasterVolumeLevelScalar(float(REGLAGES.get("volume_micro_avant", 1.0)) if volume < 0.01 else volume, None)
        MICRO_SILENCE.update(depuis=None, vu_son=False)
    return coupe


def micro(action="etat"):
    """action = "etat", "basculer", "couper" ou "activer". Renvoie True si le micro est coupé (None si inconnu)."""
    return AUDIO.demander(_son_micro, action)


JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


# =============================================================
#  📡 STREAM DECK  -  un petit serveur web local
# =============================================================
#  La boîte à outils ouvre un petit serveur, visible seulement depuis ce PC
#  (adresse 127.0.0.1, port 8765). Le plugin Stream Deck lui parle pour
#  changer de profil, couper le micro, piloter la musique...

import http.server

PORT_SERVEUR = 8765


_ECRANS = {"en_cours": False}


def eteindre_ecrans(delai=1.0, pas=0.1, renvoi=5.0, bouge_max=40, duree_max=12 * 3600):
    """Met les écrans en veille (le PC continue de tourner) et les GARDE éteints.
    Certains périphériques envoient de faux signaux (souris qui tremble, manette, logiciel de souris)
    et Windows rallume alors les écrans : tant que tu ne touches vraiment à rien, on renvoie
    l'ordre « éteins-toi » dès que Windows voit un signal, et toutes les 5 secondes.
    On arrête dès qu'une touche ou un bouton de souris est appuyé, ou que la souris bouge de plus de 40 pixels."""
    if _ECRANS["en_cours"]:   # déjà en train de surveiller : on renvoie juste l'ordre
        _ECRANS["relancer"] = True
        return
    _ECRANS.update(en_cours=True, relancer=False)

    def surveiller():
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32

        class InfoSaisie(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

        def derniere_saisie():
            info = InfoSaisie(ctypes.sizeof(InfoSaisie), 0)
            user32.GetLastInputInfo(ctypes.byref(info))
            return info.dwTime

        def souris():
            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            return pt.x, pt.y

        def touche_appuyee():
            """Vrai si une touche du clavier ou un bouton de la souris est appuyé (ou l'a été depuis la dernière fois)."""
            return any(user32.GetAsyncKeyState(code) & 0x8001 for code in range(1, 255) if code not in (0xFF,))

        def eteindre():
            # HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, 2 = éteint. PostMessage : on n'attend pas les autres fenêtres.
            user32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2)

        try:
            time.sleep(delai)   # le temps de lâcher la souris et la touche après le clic
            touche_appuyee()    # remet à zéro le « appuyé depuis la dernière fois »
            eteindre()
            debut = dernier_envoi = time.time()
            saisie, depart = derniere_saisie(), souris()
            while time.time() - debut < duree_max:
                time.sleep(pas)
                if _ECRANS.get("relancer"):
                    _ECRANS["relancer"] = False
                    touche_appuyee()
                    saisie, depart = derniere_saisie(), souris()
                    eteindre(); dernier_envoi = time.time()
                    continue
                x, y = souris()
                if abs(x - depart[0]) + abs(y - depart[1]) > bouge_max or touche_appuyee():
                    return   # tu es revenu : on laisse les écrans se rallumer
                nouvelle = derniere_saisie()
                if nouvelle != saisie or time.time() - dernier_envoi >= renvoi:
                    saisie = nouvelle   # faux signal (ou simple rappel) : on éteint de nouveau
                    eteindre(); dernier_envoi = time.time()
        except Exception as e:
            journal(f"Écrans en veille : {e}")
        finally:
            _ECRANS["en_cours"] = False
    threading.Thread(target=surveiller, daemon=True, name="ecrans").start()


def action_pc(action):
    import ctypes
    if action == "verrouiller":
        ctypes.windll.user32.LockWorkStation()
    elif action == "veille":
        # SetSuspendState(hibernation=False) = vraie mise en veille
        ctypes.windll.powrprof.SetSuspendState(False, False, False)
    elif action == "ecrans":
        eteindre_ecrans()
    elif action == "eteindre":
        subprocess.run(["shutdown", "/s", "/t", "10"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    elif action == "redemarrer":
        subprocess.run(["shutdown", "/r", "/t", "10"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


# =============================================================
#  LES PICTOS
#  Des icônes fines, toutes dessinées pareil (jeu « Lucide », licence ISC).
#  Chaque picto est rangé comme un masque gris (0 = transparent, 255 = plein) ;
#  icone("bell", GRIS) fabrique l'image dans la couleur voulue.
#  Pas besoin de Pillow : on écrit nous-mêmes un petit PNG.
# =============================================================

import zlib

MASQUES_ICONES = {
    ("save", 16): "eNpjYEADHJ1794PBShMwv+n3if+3QPynX11A/L2Hxf5ngRiiF7+5Aan9+4X/ry4AAkvh898tQXyG/f9BYBWD0MNVYD4jnwAQMIPZYMwL4vPC+TvB6v/vgPKh5q35LwzhQ+3L/i+KjQ93D5B/eC8DQxvMvbf+n/jdBvRP3Z79ULCnjh3dtwwAJWBksw==",
    ("save", 14): "eNpjYEAB1qcePbkPBNuVQLxLuw7dKigoyDv1UBHIe54xaS9IlP/YfVkQr+A/EPwN4DuxC8RjdAgAAmGGjOcgHgOnABBwQnl+f0BK//hCeBPPOgDBuYkQHsTMvZMweee27b6WAATXdm87x8BgdfHTl/dA8OXTRStUNzMAAMntTUQ=",
    ("activity", 14): "eNpjYGBgUI1nQAKL/ysgOIwv/2cgeMb/L2xA8KoeJH1ig/MOzpD+7whhWsxf/ted4VI7A2P5kvkW9gvmZTAydJ9n8Pq7ZIEdRIXLP8mZB+Ba2b8kPKhAmLvl/H9DBC/n/3NGBE/1/3xkt8bLgUgAbNQldg==",
    ("activity", 16): "eNpjYAACczMGZMDy5g0LMt/6/39rZH7L7z/NyPwzR46cRuKK/aup+SuG4Mf9NzH9Hw3lmO3d//Y+E9OrxQwM+sv27zUD8tcbMzAsfsnEdPctkA9VFgPSE4dq5j8xFDuPnsbnJhs0N6P7CeZnANRCMXU=",
    ("bell", 14): "eNpjYAACk9JSEwYoYJ7//8GD/3OZIby293YMDPbvW8Ec1o9ZICr7AyuIUvyvC6L0/iuCKKP/ciBK7r8hiAr4ww6iOP76g6ieyxDDrnQDCf5X1RBe7Ss+Boa1/8/sB4Mz/zcwMBRPgIMMiCJtIyNtBjjo/PKlA8FjTU1lATMAo74ubQ==",
    ("bell", 16): "eNpjYAAB3fR0XQY44Fv7HwhW80G5zAd+VSgoVP46wAzhR/+PA1Hx/6Mg/JWPGEEU46MVEP7BvRB63wEIfWEDhN54HkwxfpwI4U/6ANan/z8Rwk/6rweiJvwQhfBFf/QDSeef1wug4PoPZwaGVf+RwBqg6wSQANSFDNNycqYyIIGV//+vQOZzREezQ1gAUoM88A==",
    ("brush", 14): "eNpjYMAKLI/fLYZzHL+uq/3rCuXYf1nAxHC/BMKxA3FqfumCOTaf5zMx1P6NB3O0P81lYmiAchjkKpkYmv7GgtluZ28XMTT+gXCEPy9t/utxC8Jhrv7DxXClDmpR2v/pDCY/wqA8wb1/b/3exgJzEqNXVSgzjAMAa8Aq+A==",
    ("brush", 16): "eNpjYMAFGDO3zlZB4s7+f+ntG1E4d9b/ZgaD/0kI2WYGhuD/ochcp6+X2cBcpjn/mxgY7L9el4RId4K5X25CuQwxRQwMtl9uQLhsrcfW6TNYfYJyGWb8O/rircyHm1IQLsuPOUB7M/3EIVyZI//9GNT+Z8Dc5f3/hqb6/p/ycHfnfv///2cCkr/Eo5LlEDwAvdw4/A==",
    ("chart-column", 14): "eNpjYEABm1yRec8zgATralkknvB/W1Qesy8zEk/tvxoST+O/BoSXKobM+xOEzPuLwquXZ24T5engAvLObUuAAUcGBuuL72HgAKqbGQBKDTHZ",
    ("chart-column", 16): "eNpjYEADJcWo/P37wVS0OApf5H8mCl/sfxYGv7gYlQ9hYeGLR6PyM/+LoPCz/oui8CO+8fB8i2BYuxbE33uYgYEVjJiZQfy234f3wwHQBRz1e1D4aAAADD5A+g==",
    ("check", 14): "eNpjYCAKiCNzXL9ZIThu3yYywjle3yeBOLJ97CDODzCHQfbFNk4Gnx+Tocq0Xu4K+zkFrkf71X8EB8gtZWQgFQAA7QESTQ==",
    ("check", 16): "eNpjYCAf2K5nQ+bafTnNgcS1/3xWEJn7BcJlX28L4Z4TAotznPliz8Dg8PW8MFSh4Lkv9g5fLgjDdQpf+Pr1ogiSUSIXUbhAM9nJ9gMA1ecX8A==",
    ("chevron-down", 14): "eNpjYCAXMIYwgyjmEEYQJfRhMZDLvPi9IFjSDMhlXvzBDKoWyEVwQFwkDgODri4DRQAAcfANzw==",
    ("chevron-down", 16): "eNpjYKA6KK2H0PUlUPp/O4hq/18HVdAOEmiHiMIEkLkgARQuA0N1NQNtAABbAxIn",
    ("chevron-right", 14): "eNpjYMAPmMSQeQEfzJB4zIvxcpd80ELiLULioahE1YZqA5MoAxEAAFJiDcw=",
    ("chevron-right", 16): "eNpjYCADlNaj8uv/t6MKtBMhUIPCb/tfh0c9GrcWzbTiKgZyAQAhtxIj",
    ("circle-stop", 14): "eNpFjjsOgkAARGfLxYQoXod4AZbC9QKUVPykWjjJXozCDyWNgN0uuhIRSJzuTSZ5AwCWn+c+xZK4M3X96aIZpC4cwCm1nCBR7jJxVQzaCRAWBIygaCl7bcHHvh+P2L297AKEDdCEwDXNbn+6p8w44JPBcOyNt3kWIKck4QRlbyEeVsNh+PmlEjZgCyXnMmp1VelHtB6lfn5m8+svwxJARA==",
    ("circle-stop", 16): "eNpFj80NgkAQhd8NMFKBSoJe0RoENYBFyGkb0YNEqzD+XQUK2A5ItpL1jxs4goi+ZA6TeTPzPqCU6jLmqvhKDx9U6r7WP21X5DvPMLxdLrrVVEin9jlStIFtYTeLTrGB9jwAo5jzeAgcn6pDPpBIzmUCzGkcUB/gvK4BLQIy/71JC5tcIKr8F8CnsXI7AVZ5L7KA81XBqpg2/2avJdBKmzwTmWp13r3XM/xDLjpfnqziycL2j9BnzKvp3nL7VI8=",
    ("clipboard", 14): "eNpjYGBgsKhvaKi3YAADIe8398+fv//GWxDEefb/f66CQt7//8+EGBh8/vGf/A8EJ/j/eTMwBP9lYNMzMNBjY/gbBOZBAfV4AX+ZIRyWfwEMDApfb58Hg9tf5IFiquUNYFCuysAAAD0FOlQ=",
    ("clipboard", 16): "eNpjYAAC9wIgcGOAAuaA/2Dgzwzmpn77/19LQED7//9vqUAu+8/98/4f3b//6P+5B36yMTCI/c/imLYfCKaxZ/8XBfNhBg0In/tfjwAU9P3lBoou+Q8HiyHeK4CCAKAHAXL1TAY=",
    ("clock", 14): "eNpjYGBg4PItKfHlZICA/Hd/7t//+y4PzJn1o1qIg0Oo5scsIKfguw0Dw7y5DAw23/MZON9VAYVWLAcS1W85fX4JwHiCv72LboP0rjjECyTvFBbdBfFCX78tZ2C4V+jzRwjE5ancziD8x5v7QzXUWoaa91wM+T9tIBy7nyD7Z32v4mNg4Kv6PgssmPf2x/XrP97kQTVw+pYU+4BdDQAxVjiQ",
    ("clock", 16): "eNpjYAACDvfUVHcOBijg7fj8Hwg+tfOCuTIX/yz0kJPzWPjnogxI9uJ7JwaG4mIGBqf3F3kYGLr/OgJF9+8HEk5/uxg4vyxhgPEZln7hcPrvieB7/XeI/68E5t+UBZLK/+Pi/yuC+IU/f0wSYFD8H+f43x1sq9z0H+EMnv8d2D8ugzoLaNfyD+wMzX9dYA51/dfEwMB1DuQeEHB+f44T4t7FHrJynkv+XJSG+ucryD9fO3jgPvRMTfWA+A4AOYVKyw==",
    ("download", 14): "eNpjYMAENdXIvOXLieIlzGVZvpxlbjyEZ/Zp2apVyz6ZQSWtPv38+dEKzNzkysBg8fGjBQOD2yYGhucZIFlLIJHxHMoDAxDv3LYEKNh2Dqjo4nsouGiF5l4AOfwq8A==",
    ("download", 16): "eNpjYMAKiotR+fv3k8Dng/D5oFz+r/0g/oSvMIHe/70HDvT974Fr6P7/69f/bgi7BGRz1///nVA2xOT2dpgtyDaB2HsPI/iH9zIwtP0+vB8KDv9uY2DgqNsD4++pY8fwKADrRTg5",
    ("external-link", 14): "eNpjYMAGNt+//+AEkOZTUFAQZfAvOPH/BQNDxu//////YmfI/nvwOQPDvSkGBgbKDDl/MzOAvOcZIG15/zIZfA5Aefn/shhYQaIgXs6/bAbZHzJQ3rRMBgaN/xoMMH3Yeee2JYBB/x8hIM/q4nsweJCG4VoAYkw3lw==",
    ("external-link", 16): "eNp1j00Kg0AMhV8Rqat6WPdKN0LbGbyIeAKHlM6ZurAu0mSGCII+SHgfCfkBTtQQ0afb8Y/fQPUIUplK4MkLAfc1Znb8IuEQc79jB2UNkWcvMxpjzwOKQl1iRYyjcf0dLtaZ8m1zNm9ztg+IQXOf7hHFtVeu2jnz3F4P3vwDgkJIlQ==",
    ("folder", 14): "eNpjYEAGHIvu3r+7gA3KS/9YWlD2dqICEMgxM9ReAgoF/vwPAvekwTwGfgMgMH1WDOFBwKVacnnld1lgHJZ75Xrf/sPBVx0GGd8AKPCVYUAFAMy8NEk=",
    ("folder", 16): "eNpjYEAD4dv3798WAufq/72yf/+NvzYwfvp/SQYGzlvv9oPA9nCGrP+iQFG1pWD+lb96ED4USP1Pz0bmi/3Pojbf/39/ARxM+O/HvPbffzj4t4YJ6FgBOOBkwAAA/YBEUA==",
    ("folder-open", 14): "eNpjYEAGHIvu3n+8jg3KS/9YWlDwrl9BQUGKkYGh9hJQKOjnfyA4xgHhMfAbGBjY//MA8Zi6z54Hgf+LWIG82B9tDSDQ8iWy9hLr3YkQA5neJtdeEj0oDuEZ/teEmAIGRc8Yyu+yQDmMu5Yy6H37DwN/nBgYZHwDIMBfkwENAABniT7B",
    ("folder-open", 16): "eNpjYEAD4dv3798eAufq/72yf//NP9Ywfvp/SQYGrltv9wPBClUGhqz/okBR9aUg/qtrUD6TABhU/BcC851e/4eCtcxAPuu96wUQ0P8/CMjP+O8ONdz4fxiQv24/zLLi/xJAPgs7jL/1GkM22D4IYPk0lcH/f38BDEz778fAvPYfzLL/fzeyAlVxCsAABwMmAADM81IZ",
    ("gamepad-2", 14): "eNpjYMADGGPW7QeDddGMDAzVv1dOAIOVv6sZWF4XM7jxgFWVvmJW+a9n/qeGl4FBeK/zfxWn/9r//v8vYKgwzpP47xj7hYH3ZxQzQ6MxA8O3mKK7DAz6HgEBLmwMDPeLCh8w8p34DwQn+BgfFmj83HTxrhIDg/K9i5t+qjM4LpsoDDJfZNIyR3yuZAAAbwI5Ng==",
    ("gamepad-2", 16): "eNpjYCAEmFxyC8Ag14UJyBU58R8OTggzMMz9lSAqAAaiib/nMDC8XM5gtpoVpJGZecVLBq7/5Zar/1eKA/mr1lT851L/H7kKqDOcobjE0jL6v7rzfzvmov/yDEA+A4PDf6eo/2oM4tFcAgJcQB0a/yPT/0syiB4EWXZQlEH6f5r7/zrtc19qCwpqv5zTrv/vwrju//+XtiDrbF/+/7+GkYHJK0kc4nDxJE8mgr4DAJjhS4k=",
    ("globe", 14): "eNotzksOgjAUheEzrU58LEMTXQBxboCtgIMyoaykCaQb0RiUJeBzC4ImSgpaHwU5sz+5yf0AoGN7nk3wn5t/9XKnCV6y/Wa7C0quYyEN8z2ZfuaGdEFyH1EMxCFYRqxnD2cGBCf0Xya9C1EmQiRSiAelhRCyrYJaaoCjry8PGCqze2OIlsAqRHDtwK0MW43GypxV9X8u/XQdp0zyBuNktezitFCi1Vaj/gHze1WQ",
    ("globe", 16): "eNpdj78OwWAUxY9JCbt/L0IMfEjViDfQDsz+7AwaXoP2McyaqHyDp+hQVE3td31FDE5ykntyb3LPD5BS1MlEVfBV3gxI6r7Ov2OFR9bT80Ir4pVky32m02BII+bzHLCNm3DcVOp8BIs3yDx2KIoZsBAF7B8KIw09qgF16sqhYZBzuEgfHLpI6/+5SSo0qgI1ea9RI32zUBJTYC6KsK9prOI23OTfCR2xBLKuzwzqD0hv+W7m09cOPC+wI17+8oQJT2jmfoTaeNz90L0A5GBxUQ==",
    ("hard-drive", 14): "eNpjYEAD6v4BQOCvBua4/fkPBn9cgRzG8ysYQYKMK88D6aA/GhANGn8DGRgvLoPpX36RMez/ngVQsOd/aN27BXDwrq72EqMdo44wWOml2tpLkm+ldqVBeeV3WWCmsNwr1/v2Hw6+6jDI+AZAga8MmpMBINE/6w==",
    ("hard-drive", 16): "eNpjYMAEHAJgwAHl9vz5DwZ/usFcx/9LCsBg6X9HEP/gE6hCjqcHgKTD/2yYObn/7RgY9j1mh/HZH+9jcPv/bD8cPPvvmv//KIJ/9H9+9n9RZmYGVogGsf9ZQP6qNVzfwpH4lpYM0eIwvv///gI4mPDfj3ntv/9w8G8NEwMDpwAccGL6FQDRWVQ6",
    ("layout-dashboard", 14): "eNpjYEABDffu37+op3fx/v279QwMT1cVFDyrrn5WULDqKQPD8wwGhku1tZcYGDKew3jR/4HgKIzHYBkQ4MPPwPDg2IIF70pFJi5YMM+LgcF73oIFE0XK3i1YcOw+A4OIX0CAAwPMlKMg/VGoZsJ4TxcmJDyurn6ckLAQaHv9m/fvb+rp3Xz//k09qpsZAI/6T4c=",
    ("layout-dashboard", 16): "eNpjYEADepv2798/jZNzOpDapMvAsPn9/v1H/8fF/z+6f//7zQwM+/czMIj9z8r+LwphQ/kZ/2sKCm7vhfPV3/7///9fFpzPwCIgIMAFNH8j2LxouPk6YPvY4eYzcAAVMjHAzc/8BTTouTqcv/d2QUHN/wx0++F8qPkxYPM2wM3nmAakNuqg+5YBACnTZ9M=",
    ("list-checks", 14): "eNpjYMAPvCYwiCoAgQADQ562148ejp//geAaA8P6V98nMzIoGwCBNAMD57oeRjSdLBMXAEEllMc6A8RrBLPTt8IVTfDK+psGt6Hv178cBrgNjF1ZQBUwG/AAAEVRJWw=",
    ("list-checks", 16): "eNpjYCACGBsh2OzsDI5f17Ou2w8CxQwM6y8GfbkgiuA7fPl/VhhZs+1KQUwTEeqx8RtKECqNjBl6/tch+Bu+rv7fiaRe9ML/bhT9QiEMJAAAp6YxYw==",
    ("mic", 14): "eNpjYAACvrRUPgYY4L315s1NHhgv7LuIyI9QGC/jOQPD8wxsvKYECC+hCcTbOwnCm7QXxNs43/+nktJP/wUbQLyaZ4LHfvw8Jvi8GsQTebWcJySYd/lLYbAxtu+ezF/w5J0N1AaptidP2iThTmNYvpwBCdjaQmgAcukwMg==",
    ("mic", 16): "eNpjYAAB4bg4IQYEkH/6//9TOQR/9icLi0+zEPx9BxkYDu1D8Pfvh2AIYIXxWcHc8G88ED7Pt3AQP/u/KIQv9j8LxI//r7TuISfnw3XK/+NAfP3/aa5/nz7965L+Xx9swImn8t7r1nkpPDsOMV/z7ctMNfXMl281oRaqH/0PBEfUEQ7Su3pVjwEZ7N2LwmWwtIQyAKUQPys=",
    ("mic-off", 14): "eNpTCWZgYODNzBRgAIGAf4UMXNdefbjKCebm/iuU3ysq8j2CAcrNB5LPMxhg3CIErymh538+w93YhCYQb++kjF//8vgYJ+0F8dYsCP09HWjy7I0gXv0Dnks/f//P1dUG8cQ/TuZNCC8HyoKB8+cbnd3Xv//LgXAl254+bVcs/JcNtXL5ciBR+C8AwrO1BZERagCcKDso",
    ("mic-off", 16): "eNoTCGUAAq6YIDYGMIj638PAIHfr///rUmA+4+T/vQy1n+0cPk6FKGCc+L+PQ5GB4eBeBiiY+L8fSO7fD+OzTfw/DcxnBXPDv/GcAapYvJjnWziIn/1fdP9vkBax/1kgftJ/tbX3Z/yfzCj/PxHEN/2f5P3v2e//kzkaxMEWXnwq47p9w5L/UAcwWHx/GsknEfft/ySogM29/0DwYOn/iVABZtubN11ZGfrhAgx7wa7t+R8F5VtagqlQAQCfOE3H",
    ("monitor", 14): "eNpjYEAGHIvu3oeCuws5Mj6WFkBB6ce02ksIdZdqyeXVXEHwrlZ7/j2yHwqO/HVnCO6dMGHCzZtAojcIrMIz4cSJBE+Y+ivvP39+f4UBAwAA7Is5/w==",
    ("monitor", 16): "eNpjYEAD4dv3w8H2cAb9v1cQ/Ct/9TL+SyLUSv1Pz/4viuCL/c+iNt//f38BEJSUgMgJ//2Y1/77Dwf/1jAxMHAKAMHhwyCSE6LNbO/+9+/37zWDGQPkAwGCjwwAOHtLqg==",
    ("moon", 14): "eNpjYEADjH7LL1XCOPwb/9z7YwPlMO1+bLxoE0wq6pcew45pMN6WlQwMU8/CeLdLGRj0f5cBWTZ1DAx3ioGMhF/Hpm/6c5uBYetKkAqNru2zbmxhYAj/bQDRYvgnDGj3zkdGII7x4x2MINt3/1lbVLT2zy5+iP3R2x492hbFhO5iBgCK6y5E",
    ("moon", 16): "eNpjYMACnCZuKUbwxHb///+/Ac6VuP8p9fAVZjh/zycjho+9cK7z/xwGhk99cP6kLxwMDAduwdVvOwUk/P9PYmJgYG4tZGDYchokWvv/Wm/v9f+bGRj6v7CDBHz2vH9/5D/QGMf/aTCt6f8dgOSBD4YQrtGH/SBK8v7nEl4GBt6Sz/clweLiW/9/P3f+x/8t4jCNdhO2bJlgi82nDABTQjyC",
    ("pause", 14): "eNpjYEADagEODAwOAapgjuCX//+jov///yII4mn817hUW3sJSNGHh2o7g3yAJQODZYA8uosZAGG6OhI=",
    ("pause", 16): "eNpjYMAEHAJMDAxMAhxQbuav/8/V1Z///5UJ4e+9XfM/I+N/ze29EP7+/WL/s7L/i+7fPzB8dPdk//v/Vk397f9/WVAPcAmwMDCwCHBh8SoDAB9/TAM=",
    ("picture-in-picture-2", 14): "eNpjYEABMr4BUGDFwKD77T8c9DKU32WBqap4wFB7Ca4n4zkyz+cAjMcoICDAxwDl6T8BmXJRFMKbecbRwcHlZV7hM3UFWYYVy0Fil2ql7gOVOC3cxsjAwHqvnIFFx0CXKfAvSN9XHajp6v4BAb4yqG5mAADDjjgR",
    ("picture-in-picture-2", 16): "eNpjYEAHnAIwwAfksaz99x8O7mgyhP3vL4CB4terGLL/iyK07t+Pwc9C5hcXI+T5gBZwMsD4mndB5v9bywLlr3pVDLRgwv+QjP+SUJOAQOx/lvG/K/v3r2OF8xkCNoH4i19D1PtBbdKAmLeGCW431D50AAAHkUlA",
    ("play", 14): "eNpjYEAFohdSGRE8jf//96si8aLPfy9ngfM0WCq+nTOC8xgYVA/86eSE8xgY0z7cVkHwUt/dVkJS2cWJzRRUG5BtF7uL7DJkAADxbiaL",
    ("play", 16): "eNpjYMAAJZ08KPz9/x+4o/DvXP6/SBiJv5+t9serSCQ+A4PW0f9bZJH4DEw5nz5lMyH4DAxyW/4f5kDiy27+f5AVRX0OEw7z2Op+vIzE7Z7/91HcW9TLw4ATAAAoszG8",
    ("refresh-cw", 14): "eNpjYEADjH7LL11aHcnktgnI4d/4Z21lxbo/Z9qeMzAw7XlkDFKhdf4PkBf1Sw/Esf3z//9bBoYtK8GaeQICAlwYGG6XwkzTqWBgaDKE8UpuMzA4BAT4coB5q7YwMLz9//+PNYhj+CeMgeH537OKII7x4x2MQF7r2R9LC4rW/tnFDxQ74M2WvPPRo21RTOguZgAAmYo1xA==",
    ("refresh-cw", 16): "eNpjYMACnCZu2TLFh4mhpBjEE9vz/9u5c1//XzDavx/Ilbj/KY2dgYEz9v6nJyD+ns9GYE1xbb/+A/lO/3PAXK5v////38rAMOkLO8RQDgEBUU4Ghm2nEPaAzC8uRvBPbwGaKyogwAHhsn/pA6oHGvONC8xP++/AwLD//6+OODDX6MM+ILn/ycdn8UB53tLP9yVB/P2ax/5/PXv+x/8t4iBVQPMZ3aZs2TLBFptPGQBEWkYx",
    ("search", 14): "eNpjYEADIs0Hb+wq5IRwbF696Cud9fm6Mogj/W4NL5CSOXmdHUh13WMHK5H6Fg8kz3ZCtW9dBCQe5kF5M7cBiRP9UN6uuUCi+rUQmKP7xx9I8t47JQekjB9fZwQJKl38vm7qrr/n/+WC1bAmLdoxK4Ah428asgvTtqI5GQCWTCq5",
    ("search", 16): "eNpjYMAE4iUrd86JYIFxoz7/u3zkyf/LShBu+L9dIJbP8ydSIK7Ixx3MYHHld+tBVOE/Zai+yn8yQHLdZZg5Wv8jgOSuozC+zP9kIDn3BROU7/jfHWT8/1Aof/VXbiDJcumNBpib878BTKs++1BrIOW69P//Lqg5W/8DwZfmSf87oToVojJ9eBkYev/XoHqsphDDrwAWGTei",
    ("settings", 14): "eNpjYAAC7twcLgY42Pj27UYoU1FD4Ed0zHcBDUUgJ+3v/+9PxcQefP//N5WB4XqnZbKom6tosmXXNQaGHXdUWY/8+XOYVfnudgYGiRvTvX6pqPzynHFDgoFB/MZU/59KSj/9p10XY2DYdUeZ49iPn8c4VO7uZGC41WOZLBYSLJZs0XuTgSHj///v94WF73///z8DaKGGpsD36JhvAprqUOdse/t2C8KdHKmpHGAGAPUDQ3s=",
    ("settings", 16): "eNpNj78OwWAUxY8v1aSDV1ALE0kfwp+EJ1BThw6IXT1B7dKtb8AnIiFM3Sw2mogFQ6futeh3tTrUmc5JTn73HiBVyTBKyMXORGeW5waZJtUzX1zcXE9Ua8JzbwsJmIntO9SBQRhthQUcrwWZdTnvsiL8AzChJTrx4xG3wWmSAOZUXj8V5cUrZKdAm1T+yvOYVmjFQRA3k/4Q2F8gs17Kkwv+DrDE5ndPD6ONmAKSc3e9j6p+PPfuSNmPGo1GpP3tORGd/vZA0ftK5r6CTliK",
    ("skip-back", 14): "eNpjYMAOZLRBZHk4mOP0eieI2jsJRBb++bQXxuNc/KdkMownd+a1E8MkKE//1Rk5BjhP9yUyD1Ul0JRFSKaAbfi8F8X23Sgu00V3KwBwoirw",
    ("skip-back", 16): "eNpjYMAN+MCkeDSUm/A9FERl/hcBUSyT/v/PAjGy/osCSZH9/+ch8Q0efI0UQ/Ajv941YEDwS//vEmJgEIXzq9D4DBGo6jHMA9s3H8LP/C+M4h4k94aj+ocdix8B7bs32A==",
    ("skip-forward", 14): "eNpjYEAFalLIvN2vncB0WDmI3Pv5dyGInrQXzJtU8mcRJ4LH4PT6jCyCxyB/9qU+Eu/0SwPsKkuRTfn8uwBhw67XjmDbw8G2a8gw4AAAlMIq4Q==",
    ("skip-forward", 16): "eNpjYMAALKjc8O/xUFa0OIjM/v9/IliJyP9MEJX1f/7/fSJAhtj/LIi8aNTXBwbIfAaDe18jYPwsIJ9BePf/chT+jv9lONSjm4dpH9w9GSAqDM29DHwMeAAAJ6M33Q==",
    ("sliders-horizontal", 14): "eNpjYAADzSAIbRIQEOAvXHsfSJkwMJz/////v7R6IPn/HAMUlJ1mQAIcYnDmFn04s2rBgn+hQQtAoJKBoRHEiwLzGsHS+0wY0AE/MsfzM5gC2f7/f28EkDjLwGAdAAJqwX8DAqzhKsVSQSQAqP0wkQ==",
    ("sliders-horizontal", 16): "eNpjYIAA8Wgog1kACHgZMv8rA2lmBoZV/0EgrBhMrWJgsCwAglzx7P81QNqSAQbMVrPC2QxITBCI+MaD4BTv33/rvwSQBIFiTD66eizmQcRWm4FpsHuALhH7vxrsHoh7/6+WBZNQ/wB9IvK/COwfOIgWB5EAI7VADA==",
    ("sparkles", 14): "eNpjYAABHx8GBOD49pWdgeGwCYTn8P+/vcC2f5c9wLzGmzcbeXr+bbYA8w5Pn36YgWGJFgMDp0Pdvn/Orv/21TlwMgR8/39nljMDg8usO/+/+3sAeTOBPGcg74c3kkpHTgYGgyWsQFNmHIbYdf1/E9CGW40QntkSbpDtDgiXsX/9xo7kUJ9ACA0AiXU7PQ==",
    ("sparkles", 16): "eNpVj0EKglAYhAfCGyjPhZGHKKFlRt5AAj1FgkUXsY0nyF3aGTqCrjxBC21pxmS+t7BvNR8MP/MDI94OU4z+rQNOpin3SR/rjGch/dK2Ca4k99KrvCgxi7iQumIUcQkRDtkM0pqtZb1Yp4GJbc+miG3AjouGH9ft+JR+vLfsNhCyP1d9IBRwePjdGznxoaG65SUmnjTDHsXQl3sn6H1v/D3oeip8AXj9Tfs=",
    ("square", 14): "eNpjYEAB1qfuQ8EpawaGS7sKoGD3RQaG5xkwVRnP6cE7ty0BCradY2CwuvgeCi5aobqZAQAJlTQh",
    ("square", 16): "eNpjYEADHJ1790PB3g52Boam34dh/MO/GxkY9h5GqD28h4Fh/34EH8SmNx/FPXsZGNqQ3dsG9E/dHhh/Tx07um8ZAByHQ+Q=",
    ("stethoscope", 14): "eNpjYPAwZuDLYWQAA45FX6Yx2P0/pgfmZXw8UcOg+/rEbjCv9hJ2qvrzHp7yW2Be62mpf01vc93/qgE5TOdmcb4789uH6eRVAwaR+d80GUz/dTAwSB77/+Xfa3eggr+BIFVWr+byAWn5/9ZgI6Y8FGNgYFz8iBXME7z2tK3kyHcXiOsYBPquPlxrxIAOADkmN14=",
    ("stethoscope", 16): "eNpjYBCPZgBjKAi/8F+cIe//GlUIV//vWyA/9//baxB+xn8DsPr8/0JgfvZ/UThtlSqNzA/99/+laPx/ZTC/8j/n+htO/yO1/leAuMxnLjO0/b7x15hh449gBgauGf+jGDiW/49kYBA68f/hsU//W4CKssBmsaYe+7/aFmoG2CwkMyAAYQYEIJkBAaypa3fPtWXAAgD0fEh7",
    ("trash-2", 14): "eNpjYGBg4MlraMjlZoCCHe/On3+3HcwUUFX6naegkPdbSVWAgeH6fzi4xsAgfXK5uQEQmC8/KQ1UuncSgyIvryLDpL0MEN65yspzCN6l2tpLxPHSLSzSobxd0yAumr4LRBb/vHAeCC78LATxGCMbwCCCkYEBAEAgRD8=",
    ("trash-2", 16): "eNpjYAACoaSCgiRBBhgQvPcfCO7CBRL/2wgI2P5PAHOK9++/9f/o/v1H/9/av78YyAfzQAAoAuQzZP8XhWgT+5/FAOVHi4tHI/FF/mdm/hdB8IGsLDBJJJ/nW0TENx4k81kZgAjKj/tvJwAG9v9jQXz+u/+h4C4fxHtA34IA2McAhghYnQ==",
    ("triangle-alert", 14): "eNpjYMAAVteumsM5bLd2773OCuMVfZNT+J4H5Yi8b9LSbH0nDOFNe8K9bBnPs0lgjs6fGIblyxnif2mCeLuOMzIsWczAdGorkOPzD2i4uDjQmn/uDKw3FwGF0jOAxLKrLPFfpYGMgAAgIfstOu9DWgIUpH/K4trw+OHjp89fvHrz9u06TlQHAwCwIjQp",
    ("triangle-alert", 16): "eNpjYMAGtFev1kPicj149fo+B4Lf8N/G/n8NnCvzdSUDw5rPUjD+0u/yxcWKPxZAuZb/Whj272do/2cK5jKeeMoD4vM+P8oI4sf+j2Ng2LuXgSHpfwSQy/3kFFDY0pKBgensQ04GhqZ/VgwQPoPt/1oG6W/LQJpWrQWTXyRz/muDWMzMIFLvf7rlv5v74eDmX1OGsJ0I/s4oDJ8CAFOMRFI=",
    ("upload", 14): "eNpjYMAAzMuWMsM5LMv//1/GAuOs+nDhwseVUG7FR4vlyy0/lUN4UtoMy5cz6EjBdQJ5SADO2+QKJJYtAxJumxgYnmcAGcbGQCLjOZQHBiDeuW0JULDtHAOD1cX3UHDRCs3BAOyIKvo=",
    ("upload", 16): "eNptzzEOgCAMBdA66aSHxdnRRAT1QJCacCYXGKooAkb+0v+adChAMdP0ISfiGQVZS3OkJLnvC4nA7lgBsdqONiyuiXiPGG8oumfJvj+NxW1+6bs2yUYDjM5giHEjQDOo12qof4+eza04QA==",
    ("volume-1", 14): "eNpjYMAAGupIHO/vX9nhHL+fJ/4LQZhmH/7/n2z3X4jXF8SreRBgwWD7X8jqnyGQV3sJSNj9F2Y404TMO12HpNLynzmQZ/ry//8p9v+FIaag2gC2/cdHdlwuQwAAWaQnIw==",
    ("volume-1", 16): "eNpjYMAGBJhRuB7friILeH7/+V8UxnEvqP1xtgbOd/v///9+waz/ohybLED8rP8qPCBSlO3+ERA/G6wSRNb+40DhN/7jQlbP+vAYSL0L3LwN5hALCuqQ7cNwD1jg61UWfP5BAgBNPzOM",
    ("volume-2", 14): "eNpjYMAAGupIHO/vX9kZGHi9wBy/nyf+CzEw2P0LZjD78P//ZLv/Qry+DNOectQ8CLBgsP0vZPXPUOKvR+0loFq7/8IMZ5oYHhTAeafrGO4VwlRa/jOX/ONp+vL//yn2/4WBpsx4wo5sQwDE9h8fEbajuQwBAMjkM0w=",
    ("volume-2", 16): "eNpjYMAGBJhRuB7froIEmBkhXM/vP/+LAundi4AC7gW1P87WgPll/9MY3P7//79fMOu/KMcmC4bDz1my/qvwMDAA+Wz3jzAE/7fOBqsEkbX/OBT/xyP4jf+4FP/HwdWzPjzGEPTf0gVu3gZzht3PmRncCupg9hX9z0Rxz44FMAd+vcoCpJhw+QcJAADoSENl",
    ("wrench", 14): "eNpjYAADyZTqIFYGKAj68vTJ/3goR+9Ho9OXFRypENnZe6W+LOdY+98dzDtWp/y7dd3Ht+Vg3o4FDJG/3tu8BOu0/TKFgUFepP2DMJBj83klx+z5Fdt+hQI5Vp9Wc6z5tOHMdH0gx/TjGo6Vn6ygdh3fzrHiszXMGWe2b/hiB+MwWF27bMWAHQAAJlo1KQ==",
    ("wrench", 16): "eNpjYIAAJqu0IAEGOLC4/f///0+cMK76pxt2vf86GPig/M0vZdr+9zK0v+OFaP5RK/Z/DWPn//9+YD73/wyWC1+W/p/7PwYi/34hg9iF/70e/x1BXMaJ/2sZGFjEJe7fYQVxJ/zvYWxblN7w8rM1SLr/fy9QxZf/3zfrgbh9//uAKnoZeVnBZqX9n8Aw4X8f3KWbLzD2Ap0CB43/TgNVIAB7y7YcRgacAACt/UVY",
    ("x", 14): "eNpjYMALxJEp4d8ZICrjtxCYm/E3A0rAuAgOiIvEQeWhqEQxBc0GFNtxAwAUFhov",
    ("x", 16): "eNpjYCAZlNZD6PoSKP2/HUS1/6+DKmgHCbRDRGECyFyQAAoXnY+mHs28Wph9tRB+cRWEriom3S8MAD+AIlE=",
}
_IMAGES_ICONES = {}


def _png(largeur, hauteur, rgba):
    """Fabrique un fichier PNG (en mémoire) à partir des pixels RVBA."""
    import struct

    def bloc(type_, donnees):
        return (struct.pack(">I", len(donnees)) + type_ + donnees
                + struct.pack(">I", zlib.crc32(type_ + donnees) & 0xFFFFFFFF))
    lignes = b"".join(b"\x00" + rgba[y * largeur * 4:(y + 1) * largeur * 4] for y in range(hauteur))
    return (b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", largeur, hauteur, 8, 6, 0, 0, 0))
            + bloc(b"IDAT", zlib.compress(lignes)) + bloc(b"IEND", b""))


def icone(nom, couleur, taille=16):
    """L'image Tk du picto `nom` dans la couleur `couleur` (ex. "#9aa0a8"). None si le picto n'existe pas."""
    cle = (nom, couleur, taille)
    if cle in _IMAGES_ICONES:
        return _IMAGES_ICONES[cle]
    masque = MASQUES_ICONES.get((nom, taille)) or MASQUES_ICONES.get((nom, 16))
    if not masque:
        return None
    alpha = zlib.decompress(base64.b64decode(masque))
    cote = int(len(alpha) ** 0.5)
    r, v, b = (int(couleur[i:i + 2], 16) for i in (1, 3, 5))
    rgba = b"".join(bytes((r, v, b, a)) for a in alpha)
    try:
        image = tk.PhotoImage(data=base64.b64encode(_png(cote, cote, rgba)).decode(), format="png")
    except tk.TclError:
        image = None
    _IMAGES_ICONES[cle] = image
    return image


# =============================================================
#  LES BRIQUES D'AFFICHAGE
#  Des petits éléments réutilisés partout (boutons, onglets,
#  interrupteurs...). Les écrire une seule fois ici garantit que
#  toutes les pages se ressemblent.
# =============================================================

SURFACE = "#1a1c20"    # fond des boutons discrets et des lignes cliquables
SURVOL = "#22252a"     # le même, quand la souris passe dessus
CHAMP = "#0e0f11"      # fond des zones où on écrit
ETEINT = "#5f656d"     # texte désactivé, petites infos
PISTE = "#1e2024"      # le fond vide des jauges
NEUTRE = "#5a6068"     # jauge « rien à signaler » (disques...)
COULEURS_ACCENT = {"Cyan": CYAN, "Rose": ROSE, "Violet": VIOLET, "Vert": VERT}
COULEUR_NIVEAU = {"alerte": ROUGE, "attention": ORANGE, "info": CYAN, "ok": VERT, "inconnu": GRIS}


def police(taille=10, gras=False):
    """Segoe UI, et Segoe UI Semibold pour ce qui doit ressortir (plus fin que le gras)."""
    if gras and sys.platform == "win32":
        return ("Segoe UI Semibold", taille, "normal")
    return ("Segoe UI", taille, "bold" if gras else "normal")


# Les émojis du début des textes de boutons deviennent des pictos fins (voir icones.py)
EMOJI_VERS_ICONE = {"🔄": "refresh-cw", "🚀": "play", "✅": "check", "✓": "check", "💾": "save", "🔍": "search",
                    "🔎": "search", "🧹": "brush", "📂": "folder-open", "📁": "folder", "🪟": "external-link",
                    "⬇": "download", "⬆": "upload", "✨": "sparkles", "🩺": "stethoscope", "🌐": "globe",
                    "📋": "clipboard", "⏳": "clock", "⚠": "triangle-alert"}


def separer_icone(texte):
    """« 🔄 Actualiser » -> ("refresh-cw", "Actualiser"). Sans émoji au début : (None, texte)."""
    morceau = (texte or "").lstrip()
    for emoji, nom in EMOJI_VERS_ICONE.items():
        if morceau.startswith(emoji):
            return nom, morceau[len(emoji):].lstrip("\ufe0f ").strip()
    return None, texte


def pluriel(phrase, nombre):
    """« 1 appli(s) » -> « 1 appli », « 3 appli(s) » -> « 3 applis »."""
    return phrase.replace("(s)", "s" if nombre > 1 else "")


def sans_accents(texte):
    """« Réglages » -> « reglages » : pour que la recherche trouve même sans les accents."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn")


class Bouton(tk.Label):
    """Un bouton plat. style = "principal" (couleur d'accent), "succes", "danger" ou "discret"."""

    def __init__(self, parent, texte, commande=None, style="discret", petit=False):
        self.commande, self.style, self.actif, self.petit = commande, style, True, petit
        self.nom_icone, texte = separer_icone(texte)
        fond, encre = self.couleurs()
        super().__init__(parent, text=texte, bg=fond, fg=encre, font=police(9 if petit else 10, True),
                         padx=10 if petit else 14, pady=3 if petit else 6, cursor="hand2", compound="left",
                         highlightthickness=1, highlightbackground=BORD if style == "discret" else fond)
        self.poser_icone(encre)
        self.bind("<Button-1>", self.clic)
        self.bind("<Enter>", lambda e: self.actif and self.config(bg=self.couleurs(survol=True)[0]))
        self.bind("<Leave>", lambda e: self.actif and self.config(bg=self.couleurs()[0]))

    def couleurs(self, survol=False):
        base = {"principal": ACCENT, "succes": ACCENT, "danger": ROUGE}.get(self.style)   # un seul bouton coloré : l'action principale
        if base is None:
            return (SURVOL if survol else SURFACE), TEXTE
        return (melanger(base, "#ffffff", 0.25) if survol else base), texte_sur(base)

    def poser_icone(self, encre):
        image = icone(self.nom_icone, encre, 14) if self.nom_icone else None
        self.config(image=image or "", padx=(8 if self.petit else 12) if image else (10 if self.petit else 14))
        if image:
            self.config(text="  " + self.cget("text").strip() if self.cget("text").strip() else "")
        self.image = image   # Tk oublie l'image si on ne la garde pas quelque part

    def clic(self, _evt=None):
        if self.actif and self.commande:
            self.commande()

    def activer(self, oui=True):
        """Bouton utilisable (True) ou grisé (False)."""
        self.actif = bool(oui)
        fond, encre = self.couleurs() if oui else (CARTE, ETEINT)
        self.config(bg=fond, fg=encre, cursor="hand2" if oui else "arrow",
                    highlightbackground=BORD if self.style == "discret" or not oui else fond)
        self.poser_icone(encre)

    def changer(self, texte=None, style=None):
        if style:
            self.style = style
        if texte is not None:
            self.nom_icone, texte = separer_icone(texte)
            self.config(text=texte)
        self.activer(self.actif)


class Interrupteur(tk.Canvas):
    """Un interrupteur oui / non (comme sur un téléphone)."""

    def __init__(self, parent, valeur=False, commande=None, fond=CARTE):
        super().__init__(parent, width=42, height=22, bg=fond, highlightthickness=0, cursor="hand2")
        self.valeur, self.commande = bool(valeur), commande
        self.bind("<Button-1>", self.basculer)
        self.dessiner()

    def dessiner(self):
        self.delete("all")
        self.create_line(11, 11, 31, 11, width=18, capstyle="round", fill=ACCENT if self.valeur else "#2a2d33")
        x = 31 if self.valeur else 11
        self.create_oval(x - 7, 4, x + 7, 18, fill="white" if self.valeur else GRIS, outline="")

    def basculer(self, _evt=None):
        self.valeur = not self.valeur
        self.dessiner()
        if self.commande:
            self.commande(self.valeur)

    def get(self):
        return self.valeur

    def set(self, valeur):
        self.valeur = bool(valeur)
        self.dessiner()


class Jauge(tk.Canvas):
    """Une barre de progression fine aux bouts arrondis."""

    def __init__(self, parent, couleur=CYAN, fond=CARTE, epaisseur=5):
        super().__init__(parent, height=epaisseur + 7, width=1, bg=fond, highlightthickness=0)
        self.couleur, self.fond, self.epaisseur, self.fraction = couleur, fond, epaisseur, 0
        self.bind("<Configure>", lambda e: self.regler(self.fraction, self.couleur))

    def regler(self, fraction, couleur=None):
        self.fraction, self.couleur = max(0, min(1, fraction or 0)), couleur or self.couleur
        self.delete("all")
        larg, milieu, e = max(self.winfo_width(), 40), (self.epaisseur + 7) // 2, self.epaisseur
        self.create_line(e, milieu, larg - e, milieu, fill=PISTE, width=e, capstyle="round")
        if self.fraction > 0:
            fin = e + (larg - 2 * e) * self.fraction
            self.create_line(e, milieu, fin, milieu, fill=self.couleur, width=e, capstyle="round")


class Onglets(tk.Frame):
    """Des onglets en haut d'une page. Chaque onglet a son propre cadre ; on ne montre que celui choisi."""

    def __init__(self, parent, fond=FOND):
        super().__init__(parent, bg=fond)
        self.fond = fond
        self.barre = tk.Frame(self, bg=fond)
        self.barre.pack(fill="x")
        self.zone = tk.Frame(self, bg=fond)
        self.zone.pack(fill="both", expand=True, pady=(10, 0))
        self.pages, self.actif, self.quand_change = {}, None, None

    def ajouter(self, nom, carte=True):
        """Crée l'onglet et renvoie le cadre à remplir."""
        bouton = tk.Label(self.barre, text=nom, bg=self.fond, fg=GRIS, font=police(10), padx=12, pady=6, cursor="hand2")
        bouton.pack(side="left", padx=(0, 4))
        bouton.bind("<Button-1>", lambda e: self.choisir(nom))
        bouton.bind("<Enter>", lambda e: nom != self.actif and bouton.config(fg=TEXTE))
        bouton.bind("<Leave>", lambda e: nom != self.actif and bouton.config(fg=GRIS))
        cadre = Carte(self.zone, padx=20, pady=16) if carte else tk.Frame(self.zone, bg=self.fond)
        self.pages[nom] = (bouton, cadre)
        if self.actif is None:
            self.choisir(nom)
        return cadre

    def choisir(self, nom):
        if nom not in self.pages:
            return
        self.actif = nom
        for n, (bouton, cadre) in self.pages.items():
            if n == nom:
                bouton.config(bg=SURFACE, fg=ACCENT)
                cadre.pack(fill="both", expand=True)
            else:
                bouton.config(bg=self.fond, fg=GRIS)
                cadre.pack_forget()
        if self.quand_change:
            self.quand_change(nom)

    def pastille(self, nom, texte):
        """Ajoute un petit compteur à côté du nom de l'onglet (« Mises à jour  3 »)."""
        if nom in self.pages:
            self.pages[nom][0].config(text=f"{nom}   {texte}" if texte else nom)


class Bulle:
    """Une petite explication qui apparaît quand la souris reste sur un élément."""

    def __init__(self, widget, texte):
        self.widget, self.texte, self.fenetre, self.attente = widget, texte, None, None
        widget.bind("<Enter>", self.prevoir, add="+")
        widget.bind("<Leave>", self.cacher, add="+")
        widget.bind("<Button-1>", self.cacher, add="+")

    def prevoir(self, _evt=None):
        self.attente = self.widget.after(500, self.montrer)

    def montrer(self):
        self.attente = None
        if self.fenetre or not self.texte or not self.souris_dessus():
            return
        self.fenetre = f = tk.Toplevel(self.widget)
        f.overrideredirect(True)
        f.attributes("-topmost", True)
        tk.Label(f, text=self.texte, bg=SURFACE, fg=TEXTE, font=police(9), padx=8, pady=4, justify="left",
                 wraplength=320, highlightthickness=1, highlightbackground=BORD).pack()
        f.geometry(f"+{self.widget.winfo_rootx()}+{self.widget.winfo_rooty() + self.widget.winfo_height() + 6}")
        self.surveiller()

    def souris_dessus(self):
        try:
            x, y = self.widget.winfo_pointerxy()
            gx, gy = self.widget.winfo_rootx(), self.widget.winfo_rooty()
            if self.widget.focus_displayof() is None:   # la boîte à outils n'est pas au premier plan (jeu, autre appli)
                return False
            return (self.widget.winfo_viewable() and gx <= x < gx + self.widget.winfo_width()
                    and gy <= y < gy + self.widget.winfo_height())
        except tk.TclError:
            return False

    def surveiller(self):
        """Windows n'envoie pas toujours <Leave> (jeu lancé, écrans éteints, Alt+Tab) :
        on vérifie nous-mêmes que la souris est encore sur l'élément, sinon la bulle resterait par-dessus le jeu."""
        if not self.fenetre:
            return
        if self.souris_dessus():
            self.widget.after(300, self.surveiller)
        else:
            self.cacher()

    def cacher(self, _evt=None):
        if self.attente:
            self.widget.after_cancel(self.attente)
            self.attente = None
        if self.fenetre:
            self.fenetre.destroy()
            self.fenetre = None


def champ(parent, largeur=24, cache=False, valeur=""):
    """Une zone où on écrit, au style de l'appli."""
    c = tk.Entry(parent, show="•" if cache else "", bg=CHAMP, fg=TEXTE, insertbackground=TEXTE, relief="flat",
                 font=police(10), width=largeur, highlightthickness=1, highlightbackground=BORD, highlightcolor=ACCENT)
    if valeur != "":
        c.insert(0, str(valeur))
    return c


def petit_titre(parent, texte, fond=CARTE, couleur=GRIS):
    """Petit titre gris, au-dessus d'un bloc."""
    return tk.Label(parent, text=espacer(texte), bg=fond, fg=couleur, font=police(10), anchor="w")


def libelle(parent, texte="", taille=10, couleur=TEXTE, gras=False, fond=CARTE, largeur=None, **options):
    """Une ligne de texte. largeur = nombre de pixels avant de passer à la ligne."""
    return tk.Label(parent, text=texte, bg=fond, fg=couleur, font=police(taille, gras), anchor="w", justify="left",
                    wraplength=largeur or 0, **options)


def led(parent, couleur, fond=CARTE, taille=8):
    """La petite LED d'état (vert = ok, orange = à regarder, rouge = alerte). led.colorer(couleur) la change."""
    c = tk.Canvas(parent, width=taille, height=taille, bg=fond, highlightthickness=0, bd=0)
    rond = c.create_oval(0, 0, taille - 1, taille - 1, fill=couleur, outline="")
    c.colorer = lambda nouvelle: c.itemconfig(rond, fill=nouvelle)
    return c


def vider(cadre):
    for w in cadre.winfo_children():
        w.destroy()


def ligne_etat(parent, niveau, titre, detail="", bouton=None, action=None, fond=CARTE):
    """Une ligne « point de couleur + titre + explication (+ bouton) ». Sert aux bilans et aux listes À faire."""
    ligne = tk.Frame(parent, bg=fond)
    ligne.pack(fill="x", pady=6)
    led(ligne, COULEUR_NIVEAU.get(niveau, GRIS), fond).pack(side="left", anchor="n", pady=(6, 0), padx=(0, 12))
    if bouton and action:
        Bouton(ligne, bouton, action, petit=True).pack(side="right", anchor="n", padx=(10, 0))
    textes = tk.Frame(ligne, bg=fond)
    textes.pack(side="left", fill="x", expand=True)
    libelle(textes, titre, 10, TEXTE, True, fond).pack(fill="x")
    if detail:
        d = libelle(textes, detail, 9, GRIS, fond=fond)
        d.pack(fill="x")
        d.bind("<Configure>", lambda e: d.config(wraplength=max(120, e.width - 4)))
    return ligne


class Navigation:
    """Le menu à gauche. Chaque page est un cadre ; on n'affiche que celle qui est choisie."""

    def __init__(self, menu, zone, titre, sous_titre):
        self.menu, self.zone, self.titre, self.sous_titre = menu, zone, titre, sous_titre
        self.pages = []        # liste de (cadre, nom, ligne, barre, label)
        self.aides = {}        # nom de la page -> phrase d'explication affichée sous le titre
        self.compteurs = {}    # nom -> petit compteur à droite dans le menu
        self.actuelle, self.quand_change = None, None

    def groupe(self, titre):
        tk.Label(self.menu, text=titre, bg=MENU, fg=ETEINT, font=police(9), anchor="w").pack(
            fill="x", padx=(23, 12), pady=(16, 4))

    def add(self, cadre, nom_icone, nom, aide, en_bas=False):
        ligne = tk.Frame(self.menu, bg=MENU, cursor="hand2")
        ligne.pack(fill="x", side="bottom" if en_bas else "top")
        barre = tk.Frame(ligne, bg=MENU, width=3)
        barre.pack(side="left", fill="y")
        pic = tk.Label(ligne, image=icone(nom_icone, GRIS), bg=MENU, width=16)
        pic.nom_icone = nom_icone
        pic.pack(side="left", padx=(17, 12))
        lbl = tk.Label(ligne, text=nom, bg=MENU, fg=GRIS, font=police(10), anchor="w", pady=7)
        lbl.pack(side="left", fill="x", expand=True)
        compteur = tk.Label(ligne, text="", bg=MENU, fg=ORANGE, font=police(9))
        index = len(self.pages)
        for w in (ligne, lbl) + tuple(ligne.winfo_children()):
            w.bind("<Button-1>", lambda e, i=index: self.select(i))
        self.pages.append((cadre, nom, ligne, barre, lbl))
        self.aides[nom] = aide
        self.compteurs[nom] = compteur

    def compter(self, nom, nombre, couleur=ORANGE):
        """Affiche (ou retire) un compteur à côté d'une page du menu."""
        c = self.compteurs.get(nom)
        if c is None:
            return
        if nombre:
            c.config(text=f"●  {nombre}", fg=couleur)
            c.pack(side="right", padx=(0, 14))
        else:
            c.pack_forget()

    def select(self, index):
        for i, (cadre, nom, ligne, barre, lbl) in enumerate(self.pages):
            actif = i == index
            fond = SURFACE if actif else MENU
            for w in ligne.winfo_children():
                if w is barre:
                    continue
                w.config(bg=fond)
                if hasattr(w, "nom_icone"):
                    w.config(image=icone(w.nom_icone, TEXTE if actif else GRIS))
                elif w is not self.compteurs[nom]:
                    w.config(fg=TEXTE if actif else GRIS)
            ligne.config(bg=fond)
            barre.config(bg=ACCENT if actif else MENU)
            if actif:
                cadre.pack(fill="both", expand=True)
                self.titre.config(text=nom)
                self.sous_titre.config(text=self.aides.get(nom, ""))
                self.actuelle = nom
            else:
                cadre.pack_forget()
        if self.quand_change:
            self.quand_change(self.actuelle)


# =============================================================
#  LA FENÊTRE
#  Une "classe" regroupe des données et des fonctions qui vont
#  ensemble. Ici : tout ce qui concerne notre fenêtre.
#  Ce chapitre pose le décor (menu, en-tête, notifications, recherche,
#  mini-fenêtre). Les pages sont dans les chapitres suivants.
# =============================================================

NOUVEAUTES = [
    ("3.8.5", "Windows sans pubs, test de l'image en mouvement", [
        "Entretien > Nettoyer : « Couper les pubs » de Windows (menu Démarrer, écran de verrouillage, notifications, recherche), et « Remettre comme avant »",
        "Santé du PC > Écran : « Tester l'image en mouvement » pour trouver le bon réglage d'overdrive de ton écran",
    ]),
    ("3.8.4", "Mini-fenêtre jeu par jeu, relance du magasin, test de la RAM", [
        "Réglages > Jeux > Mini-fenêtre : « Sauf dans ces jeux », pour qu'elle ne s'ouvre pas dans les jeux où elle te gêne",
        "Habillement > Commandes : « Copier pour le magasin » prépare un message avec tout ce qui n'est pas encore livré, à coller dans un mail ou un SMS",
        "Santé du PC > Diagnostic : « Tester la RAM » lance le test de Windows et affiche le résultat du dernier test",
    ]),
    ("3.8.3", "Demandes complètes et tailles retenues", [
        "Fiche d'une demande e-Atal : l'agent se choisit dans ta liste, et tu notes l'article et la taille. « Faire la commande » les reprend",
        "Une taille (ou un article) que tu tapes à la main est gardée dans le catalogue, et proposée la fois suivante",
    ]),
    ("3.8.2", "Commandes liées à e-Atal", [
        "Commandes > « Demandes e-Atal en cours » : tes demandes pas encore livrées sont là, plus dans l'Historique (qui ne garde que les passées)",
        "« Faire la commande » sur une demande : la commande est créée avec son n° DIH. Tu peux aussi choisir le DIH dans n'importe quelle commande",
        "Quand e-Atal dit « Livrée » au prochain import, la commande liée est réceptionnée toute seule (et l'article va dans la fiche de l'agent)",
    ]),
    ("3.8.1", "Commander pour un agent", [
        "Nouvelle commande : choisis « Pour » un agent, puis l'article du catalogue et sa taille. La dotation collective (surpantalons) reste à part",
        "Bouton « Commander » dans la fiche d'un agent, et ses commandes en attente y sont listées",
        "Quand la commande d'un agent est reçue en entier, l'article s'ajoute tout seul à sa fiche",
    ]),
    ("3.8.0", "Les agents et leurs articles", [
        "Habillement > Agents : une fiche par agent avec ses articles et ses tailles, et la vue « Par article » (qui a quoi, en quelle taille)",
        "Tes 28 agents d'e-Atal sont déjà dedans, et un catalogue des articles de la dotation SPV avec leurs tailles",
        "Ajoute ou retire des agents, des articles du catalogue et des tailles quand tu veux",
        "Importe ta liste depuis Excel, et chaque agent retrouve ses demandes e-Atal. Tout part aussi dans l'export Excel",
    ]),
    ("3.7.2", "Mettre à jour en un clic", [
        "Nouveau bouton « Mettre à jour » en bas du menu de gauche (Toolbox et Habillement) : un clic, et la boîte cherche et installe la dernière version",
        "Aussi dans le menu de l'icône près de l'horloge (clic droit > Mettre à jour la boîte)",
    ]),
    ("3.7.1", "Recherche en plein écran, export e-Atal", [
        "La recherche (Ctrl+K) marche aussi quand la boîte est en plein écran",
        "Habillement > Historique : « Ouvrir un fichier… » lit maintenant l'export Excel d'e-Atal (.xls)",
    ]),
    ("3.7.0", "Habillement de la caserne", [
        "Clique sur « Crz Toolbox ▾ » en haut à gauche pour passer à « Crz Habillement » : Accueil, Articles, Commandes, Récap",
        "Dotation par taille et renouvellement tous les X mois (tes surpantalons de feu sont déjà saisis), commandes et réceptions même partielles, tout est modifiable",
        "Export Excel complet (récap, articles, commandes, réceptions), et les échéances proches s'affichent aussi dans le « À faire » de la Toolbox",
    ]),
    ("3.6.0", "Écran, luminosité et redémarrage", [
        "Santé du PC > Écran : vérifie que ton écran tourne à sa fréquence max (165 Hz et pas 60), et test des pixels morts",
        "Luminosité de l'écran : Jour, Soir, Nuit, dans Santé du PC > Écran et sur la nouvelle touche Stream Deck « Luminosité » (plugin 1.4.9, à réinstaller dans Réglages > Stream Deck)",
        "À faire : « Pas redémarré depuis X jours » après 7 jours, avec un bouton Redémarrer (réglable dans Réglages > Alertes)",
    ]),
    ("3.5.2", "L'heure dans la mini-fenêtre", [
        "Mini-fenêtre : l'heure en option (clic droit > Chiffres affichés, ou Réglages > Jeux), pratique en plein écran",
        "Mini-fenêtre : elle ne dépasse plus du bord de l'écran quand un chiffre s'ajoute (durée de partie)",
    ]),
    ("3.5.1", "Ping plus juste", [
        "Mini-fenêtre et touche Ping : « LAG » ne s'affiche plus pour un pic isolé ou une box lente quand Internet va bien. Il faut au moins 2 mauvais pings sur les 10 dernières secondes",
    ]),
    ("3.5.0", "Notes, souris et téléphone", [
        "Jeux > Notes : un carnet par jeu (base ARK, codes, trucs à faire), enregistré tout seul. En jeu : clic droit sur la mini-fenêtre > « Notes de <jeu> »",
        "Santé du PC > Souris et clavier : le test du clic fantôme (bouton ou touche qui double-clique tout seul)",
        "Entretien > Téléphone : envoie un fichier sur ton téléphone en scannant un QR code (même Wi-Fi). Aussi dans Jeux > Best-of",
        "Rapport : « Quand tu joues », la carte de tes heures de jeu sur 4 semaines",
        "Stream Deck : nouvelle touche « Ping » (plugin 1.4.8, à réinstaller dans Réglages > Stream Deck)",
    ]),
    ("3.4.1", "Une mini-fenêtre plus discrète", [
        "Plus petite et plus transparente par défaut. Elle redevient bien visible quand la souris passe dessus",
        "Clic droit dessus pour tout régler tout de suite : transparence (jusqu'à « Fond invisible », juste les chiffres), taille, en ligne ou en colonne, et les chiffres à afficher",
        "Clic gauche maintenu pour la déplacer où tu veux, y compris sur ton deuxième écran",
    ]),
    ("3.4.0", "Best-of Medal et ping en jeu", [
        "Jeux > Best-of : un montage des 10 dernières secondes de tes clips Medal, en paysage ou en vertical (TikTok, Shorts)",
        "Tu décoches les clips pris sans faire exprès, ils restent décochés la fois suivante",
        "La mini-fenêtre affiche ton ping, et quand ça lague elle dit d'où ça vient : « LAG BOX » (câble, Wi-Fi, PC) ou « LAG LIGNE » (SFR)",
        "Les pics de lag sont notés dans lag.txt (dossier des données). Le ping se coupe dans Réglages > Jeux",
    ]),
    ("3.3.0", "Un design plus net", [
        "Fonds gris graphite, et la couleur seulement là où elle veut dire quelque chose : CPU en cyan, GPU en rose, état en vert, orange ou rouge",
        "Des pictos fins à la place des émojis, des titres écrits normalement (plus de MAJUSCULES espacées)",
        "Plus de lueur autour des courbes et des barres, et plus de bandeau orange en haut : une petite LED dit si tout va bien",
        "Les notifications s'affichent en haut à droite, sans cacher les cartes",
    ]),
    ("3.2.0", "La mini-fenêtre te suit en jeu", [
        "Elle s'ouvre toute seule quand un jeu démarre et se range à la fin de la partie",
        "Elle affiche aussi la charge et la VRAM de la carte graphique, et la durée de ta partie",
        "Tu peux la couper dans Réglages > Jeux > « Ouvrir la mini-fenêtre pendant les parties »",
    ]),
    ("3.1.0", "Plus léger, plus sûr", [
        "Retirés : le coffre-fort, l'alerte prix, le soundboard et la page Téléphone (tu ne t'en servais pas)",
        "Le petit serveur du Stream Deck n'écoute plus que ce PC : le téléphone et le Wi-Fi n'y ont plus accès",
        "Les sites web ouverts dans ton navigateur ne peuvent plus lui envoyer d'ordres",
        "Nouvelle alerte : « Ventilateur du processeur trop lent » (avec le conseil pour la régler)",
        "Les capteurs sont lus uniquement par LibreHardwareMonitor (HWiNFO n'est plus utilisé)",
        "Les réglages du Stream Deck sont maintenant dans Réglages > Stream Deck",
    ]),
    ("3.0.0", "La grande refonte", [
        "Fini les fermetures toutes seules : la lecture du micro a été réécrite",
        "Accueil : une liste « À faire » te dit quoi regarder, avec un bouton pour y aller",
        "Graphique des températures sur 10 minutes, 1 heure ou 24 heures",
        "Santé du PC : un bilan en un coup d'œil, puis Refroidissement, Disques, Mises à jour, Diagnostic",
        "Nouveau : suivi des ventilateurs et de la pompe (avec alerte si l'un d'eux s'arrête)",
        "Nouveau : résumé de chaque partie (durée, températures max) dans Jeux > Sessions",
        "Nouveau : le profil Jeu peut se mettre tout seul quand un jeu démarre",
        "Nouveau : notifications Windows (surchauffe, disque plein, fin de partie)",
        "Nouveau : mini-fenêtre toujours visible avec les températures",
        "Nouveau : recherche rapide avec Ctrl+K (pages, profils, actions)",
        "Nouveau : page Diagnostic pour voir si tout est bien branché (capteurs, micro, Stream Deck)",
        "Menu rangé par thème, et chaque page a une phrase d'explication sous son titre",
    ]),
]

FICHIER_HISTORIQUE = DOSSIER_APPLI / "historique.json"
FICHIER_SESSIONS = DOSSIER_APPLI / "sessions.json"
PERIODES = {"10 min": (600, 2), "1 h": (3600, 12), "24 h": (86400, 288)}   # nom -> (durée, secondes par point)
ORDRE_NIVEAUX = {"alerte": 0, "attention": 1, "info": 2}


MINI_BLOCS = (("cpu", "CPU", CYAN), ("gpu", "GPU", ROSE), ("charge", "CHARGE", ROSE), ("vram", "VRAM", ROSE),
              ("ram", "RAM", VIOLET), ("ping", "PING", VERT), ("partie", "PARTIE", VERT), ("heure", "HEURE", TEXTE))
MINI_NOMS_LONGS = {"cpu": "Température du processeur", "gpu": "Température de la carte graphique",
                   "charge": "Charge de la carte graphique", "vram": "Mémoire vidéo (VRAM)", "ram": "Mémoire (RAM)",
                   "ping": "Ping et lag", "partie": "Durée de la partie (en jeu)",
                   "heure": "Heure (l'horloge de Windows est cachée en plein écran)"}
MINI_OPACITES = {"Opaque": 1.0, "Normale": 0.9, "Discrète": 0.7, "Très discrète": 0.45, "Fond invisible": 0.85}


def bornes_ecrans(fenetre):
    """(gauche, haut, largeur, hauteur) de l'ensemble des écrans, pour pouvoir poser la mini-fenêtre sur le 2e écran."""
    try:
        m = ctypes.windll.user32.GetSystemMetrics   # 76 à 79 : le « bureau virtuel » qui englobe tous les écrans
        largeur, hauteur = m(78), m(79)
        if largeur > 0 and hauteur > 0:
            return m(76), m(77), largeur, hauteur
    except (AttributeError, OSError):
        pass
    return 0, 0, fenetre.winfo_screenwidth(), fenetre.winfo_screenheight()


class BoiteAOutils:

    def __init__(self, racine, cache=False):
        self.racine = racine
        self.icone = None                 # l'icône près de l'horloge
        self.file_icone = queue.Queue()   # messages venant des autres « fils » (icône, Stream Deck)
        self.session = None               # infos de la session gaming en cours
        self.taches = {}                  # la liste « À faire » : clé -> {niveau, texte, detail, bouton, action}
        self.notifs = deque(maxlen=40)    # les dernières notifications
        self.non_lues = 0
        self.dernieres_alertes = {}       # pour ne pas répéter la même notification toutes les 2 secondes
        self.flottants = []               # panneaux posés par-dessus la page (recherche, notifications)
        self.sous_pages = {}              # nom de page -> ses onglets
        self.mini = None
        self.mini_auto = False   # True quand la mini-fenêtre a été ouverte toute seule pour une partie
        self.maj_dispo = None
        racine.title("Boîte à outils de Crz")
        if (DOSSIER_APPLI / "icone.ico").exists():   # logo de l'appli (fenêtre + barre des tâches)
            try:
                racine.iconbitmap(default=str(DOSSIER_APPLI / "icone.ico"))
            except tk.TclError:
                pass
        racine.geometry("1180x760")
        racine.minsize(1080, 700)
        racine.configure(bg=FOND)
        self.style()

        # ----- Menu à gauche -----
        menu = tk.Frame(racine, bg=MENU, width=214)
        menu.pack(side="left", fill="y")
        menu.pack_propagate(False)   # garde la largeur fixe
        # Le logo : une petite LED cyan dans un carré, puis « Crz Toolbox ▾ ».
        # Un clic dessus ouvre le menu qui fait passer de la Toolbox à l'Habillement (et retour).
        logo = self.logo = tk.Canvas(menu, bg=MENU, height=28, highlightthickness=0, cursor="hand2")
        logo.pack(fill="x", padx=(20, 0), pady=(24, 12))
        rectangle_arrondi(logo, 0, 1, 26, 27, 7, fill=SURFACE, outline=BORD)
        logo.create_oval(9, 10, 17, 18, fill=CYAN, outline="")
        gros = police(13, True)
        logo.create_text(38, 14, text="Crz", fill=TEXTE, anchor="w", font=gros)
        x_nom = 38 + tk.font.Font(font=gros).measure("Crz ")
        self.logo_nom = logo.create_text(x_nom, 14, text="Toolbox", fill=GRIS, anchor="w", font=police(13))
        self.logo_fleche = logo.create_image(x_nom + tk.font.Font(font=police(13)).measure("Toolbox") + 8, 15,
                                             image=icone("chevron-down", GRIS, 14), anchor="w")
        logo.bind("<Button-1>", self.menu_modes)
        Bulle(logo, "Passer de la Toolbox à l'Habillement de la caserne")
        self.mode = "toolbox"
        self.menu_toolbox = tk.Frame(menu, bg=MENU)   # le menu de la Toolbox ; celui de l'Habillement est à côté, caché
        self.menu_toolbox.pack(fill="both", expand=True)
        tk.Frame(racine, bg=BORD, width=1).pack(side="left", fill="y")   # trait de séparation

        # ----- Zone principale : en-tête + page -----
        principale = tk.Frame(racine, bg=FOND, padx=24, pady=20)
        principale.pack(side="left", fill="both", expand=True)
        entete = tk.Frame(principale, bg=FOND)
        entete.pack(fill="x", pady=(0, 16))
        haut = tk.Frame(entete, bg=FOND)   # 1re ligne : le titre à gauche, les boutons à droite
        haut.pack(fill="x")
        droite = tk.Frame(haut, bg=FOND)
        droite.pack(side="right", pady=(4, 0))
        titre = tk.Label(haut, text="", bg=FOND, fg=TEXTE, font=police(18, True), anchor="w")
        titre.pack(side="left", fill="x", expand=True)
        sous_titre = tk.Label(entete, text="", bg=FOND, fg=GRIS, font=police(10), anchor="w")   # 2e ligne : l'explication
        sous_titre.pack(fill="x")
        self.horloge = tk.Label(droite, text="", bg=FOND, fg=ETEINT, font=police(9))
        self.horloge.pack(side="right", padx=(16, 0))
        # L'état général : une LED + quelques mots, sans bandeau de couleur
        self.pastille = tk.Frame(droite, bg=FOND, cursor="hand2")
        self.pastille.pack(side="right", padx=(16, 0))
        self.led_etat = led(self.pastille, GRIS, FOND)
        self.led_etat.pack(side="left", padx=(0, 8))
        self.texte_etat = tk.Label(self.pastille, text="…", bg=FOND, fg=GRIS, font=police(9), cursor="hand2")
        self.texte_etat.pack(side="left")
        for w in (self.pastille, self.led_etat, self.texte_etat):
            w.bind("<Button-1>", lambda e: self.aller_a("Santé du PC", "Bilan"))
        Bulle(self.texte_etat, "L'état général de ton PC. Clique pour voir le bilan complet.")
        self.cloche = tk.Label(droite, image=icone("bell", GRIS), compound="left", text="", bg=SURFACE, fg=GRIS,
                               font=police(9, True), padx=9, pady=6, cursor="hand2", highlightthickness=1, highlightbackground=BORD)
        self.cloche.pack(side="right", padx=(8, 0))
        self.cloche.bind("<Button-1>", lambda e: self.basculer_notifs())
        Bulle(self.cloche, "Les dernières notifications")
        recherche = tk.Label(droite, image=icone("search", GRIS, 14), compound="left", text="  Rechercher            Ctrl+K",
                             bg=SURFACE, fg=GRIS, font=police(9), padx=10, pady=6, cursor="hand2",
                             highlightthickness=1, highlightbackground=BORD)
        recherche.pack(side="right", padx=(8, 0))
        recherche.bind("<Button-1>", lambda e: self.basculer_palette())
        self.bouton_maj_appli = Bouton(droite, "", self.lancer_maj_appli, "principal", petit=True)
        self.maj_horloge()
        zone = tk.Frame(principale, bg=FOND)
        zone.pack(fill="both", expand=True)
        self.message_toast = tk.Frame(racine, bg=SURFACE, highlightthickness=1, highlightbackground=BORD, padx=14, pady=10)
        self.led_toast = led(self.message_toast, CYAN, SURFACE)
        self.led_toast.pack(side="left", padx=(0, 10))
        self.texte_toast = tk.Label(self.message_toast, text="", bg=SURFACE, fg=TEXTE, font=police(10))
        self.texte_toast.pack(side="left")

        # ----- Les pages -----
        nav = self.navigation = Navigation(self.menu_toolbox, zone, titre, sous_titre)
        self.demarrer_serveur()   # pour le Stream Deck
        self.preparer_stats()     # les statistiques servent à plusieurs pages

        def page(icone, nom, aide, constructeur, carte=True, en_bas=False):
            cadre = Carte(zone, padx=20, pady=16) if carte else tk.Frame(zone, bg=FOND)
            nav.add(cadre, icone, nom, aide, en_bas)
            constructeur(cadre)

        page("settings", "Réglages", "Tout se règle ici, sans toucher au code", self.page_reglages, carte=False, en_bas=True)
        nav.groupe("Surveiller")
        page("layout-dashboard", "Accueil", "Ton PC en un coup d'œil, et ce qu'il y a à faire", self.page_accueil, carte=False)
        page("activity", "Santé du PC", "Températures, ventilateurs, disques et mises à jour", self.page_sante, carte=False)
        page("chart-column", "Rapport", "Le résumé de ta semaine : temps de jeu, températures, ménage", self.page_rapport)
        nav.groupe("Jouer")
        page("gamepad-2", "Jeux", "Lance une partie et retrouve ton temps de jeu", self.page_jeux, carte=False)
        page("sliders-horizontal", "Profils", "Un clic pour passer le PC en mode Jeu, Travail ou Silence", self.page_profils, carte=False)
        nav.groupe("Entretenir")
        page("wrench", "Entretien", "Faire de la place, ranger tes fichiers, voir ce qui se lance au démarrage", self.page_entretien, carte=False)
        self.ligne_version(self.menu_toolbox).pack(side="bottom", fill="x", padx=(17, 12), pady=(4, 10), before=nav.pages[0][2])
        nav.quand_change = self.page_changee
        self.preparer_habillement(menu, zone, titre, sous_titre)   # le 2e espace, caché tant qu'on ne l'ouvre pas
        self.aller_a("Accueil")

        # ----- Clavier, fermeture, démarrage -----
        racine.bind_all("<Control-k>", lambda e: self.basculer_palette())
        racine.bind_all("<Control-K>", lambda e: self.basculer_palette())
        racine.bind_all("<Escape>", lambda e: self.fermer_flottants(), add="+")
        racine.bind_all("<Button-1>", self.clic_ailleurs, add="+")
        racine.protocol("WM_DELETE_WINDOW", self.fermer)   # clic sur la croix
        self.racine.protocol("WM_SAVE_YOURSELF", self.arret_windows)   # Tk le déclenche quand Windows s'éteint (WM_QUERYENDSESSION)
        self.lire_file_icone()
        self.racine.after(8000, lambda: self.verifier_maj_appli(au_demarrage=True))
        self.racine.after(1500, lambda: self.creer_icone(demander=False))   # l'icône sert aussi aux notifications
        self.racine.after(20000, self.verifier_stabilite)
        if REGLAGES.get("mini_fenetre"):
            self.racine.after(1200, self.ouvrir_mini)
        if cache:   # lancé au démarrage de Windows : direct près de l'horloge
            if self.creer_icone(demander=False):
                racine.withdraw()
            else:
                racine.iconify()
        self.racine.after(1800, self.annoncer_nouveautes)

    # ---------- petits outils ----------

    def style(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure("Treeview", background=CHAMP, fieldbackground=CHAMP, foreground=TEXTE, rowheight=28,
                    font=police(10), borderwidth=0, relief="flat")
        s.configure("Treeview.Heading", background=SURFACE, foreground=GRIS, font=police(9, True), relief="flat", borderwidth=0)
        s.map("Treeview", background=[("selected", melanger(CHAMP, ACCENT, 0.30))], foreground=[("selected", "white")])
        s.map("Treeview.Heading", background=[("active", SURVOL)])
        s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])   # sans le cadre clair autour
        s.configure("TCombobox", fieldbackground=CHAMP, background=SURFACE, foreground=TEXTE, arrowcolor=ACCENT,
                    bordercolor=BORD, lightcolor=BORD, darkcolor=BORD, padding=4)
        s.map("TCombobox", fieldbackground=[("readonly", CHAMP)], foreground=[("readonly", TEXTE)],
              selectbackground=[("readonly", CHAMP)], selectforeground=[("readonly", TEXTE)])
        s.configure("Vertical.TScrollbar", background=BORD, troughcolor=CARTE, bordercolor=CARTE, arrowcolor=GRIS,
                    lightcolor=BORD, darkcolor=BORD, relief="flat")
        s.map("Vertical.TScrollbar", background=[("active", ETEINT)])
        for cle, valeur in (("background", CARTE), ("foreground", TEXTE), ("selectBackground", ACCENT), ("selectForeground", FOND)):
            self.racine.option_add(f"*TCombobox*Listbox.{cle}", valeur)

    def en_fond(self, travail, ensuite):
        """Lance `travail` en arrière-plan (la fenêtre ne gèle pas),
        puis appelle `ensuite(resultat)` quand c'est fini."""
        boite = {}

        def executer():
            try:
                boite["res"] = travail()
            except Exception as e:
                boite["res"] = e
        fil = threading.Thread(target=executer, daemon=True)
        fil.start()

        def verifier():
            if fil.is_alive():
                self.racine.after(100, verifier)   # on revérifie dans 100 ms
            else:
                ensuite(boite.get("res"))
        verifier()

    def aller_a(self, nom, onglet=None):
        """Ouvre une page du menu par son nom (et, si on veut, un de ses onglets)."""
        noms = [p[1] for p in self.navigation.pages]
        if nom in noms and self.mode != "toolbox":
            self.changer_mode("toolbox", ouvrir=False)
        if nom in noms:
            self.navigation.select(noms.index(nom))
            if onglet and nom in self.sous_pages:
                self.sous_pages[nom].choisir(onglet)
        self.fermer_flottants()

    def page_changee(self, nom):
        self.fermer_flottants()

    def toast(self, texte, niveau="ok"):
        """Un petit message qui apparaît en bas de la fenêtre et s'efface tout seul."""
        self.led_toast.colorer(COULEUR_NIVEAU.get(niveau, VERT))
        self.texte_toast.config(text=texte.rstrip(" !"))
        self.message_toast.place(relx=1.0, x=-24, y=64, anchor="ne")   # en haut à droite, sous la cloche
        self.message_toast.lift()
        if getattr(self, "fin_toast", None):
            self.racine.after_cancel(self.fin_toast)
        self.fin_toast = self.racine.after(3500, self.message_toast.place_forget)

    def maj_horloge(self):
        t = time.localtime()
        self.horloge.config(text=f"{JOURS[t.tm_wday]} {t.tm_mday} {MOIS[t.tm_mon - 1]} · {t.tm_hour:02d}:{t.tm_min:02d}")
        self.racine.after(5000, self.maj_horloge)

    def ouvrir_dossier_appli(self):
        try:
            os.startfile(DOSSIER_APPLI)
        except (AttributeError, OSError):
            self.toast(f"Dossier : {DOSSIER_APPLI}", "info")

    # ---------- la liste « À faire » ----------
    #  N'importe quelle page peut signaler un point à regarder avec self.tache(...),
    #  et le retirer avec self.tache_finie(...). L'accueil, le bilan et la pastille
    #  en haut se mettent à jour tout seuls.

    def tache(self, cle, niveau, texte, detail="", bouton="Voir", action=None, prevenir=True):
        nouvelle = cle not in self.taches or self.taches[cle]["niveau"] != niveau
        self.taches[cle] = {"niveau": niveau, "texte": texte, "detail": detail, "bouton": bouton, "action": action}
        if nouvelle:
            if prevenir and niveau in ("alerte", "attention"):
                self.notifier(texte, detail, niveau, action, cle=cle)
            self.afficher_taches()
        return nouvelle

    def tache_finie(self, cle):
        if self.taches.pop(cle, None) is not None:
            self.afficher_taches()

    def taches_triees(self):
        return sorted(self.taches.values(), key=lambda t: ORDRE_NIVEAUX.get(t["niveau"], 9))

    def afficher_taches(self):
        taches = self.taches_triees()
        importantes = [t for t in taches if t["niveau"] in ("alerte", "attention")]
        if not importantes:
            texte, couleur = "Tout va bien", VERT
        else:
            couleur = ROUGE if importantes[0]["niveau"] == "alerte" else ORANGE
            texte = pluriel(f"{len(importantes)} point(s) à regarder", len(importantes))
        self.led_etat.colorer(couleur)
        self.texte_etat.config(text=texte, fg=TEXTE if couleur == ROUGE else GRIS)
        # Le même nombre partout : menu, carte « À faire » de l'accueil et bilan
        self.navigation.compter("Santé du PC", len(taches), couleur if importantes else CYAN)
        for redessiner in ("dessiner_a_faire", "dessiner_bilan"):
            if hasattr(self, "cadre_" + redessiner.split("_", 1)[1]):
                getattr(self, redessiner)()

    # ---------- notifications ----------

    def notifier(self, titre, texte="", niveau="info", action=None, cle=None, silence=1800):
        """Ajoute une notification (cloche en haut) et prévient avec une bulle Windows si la fenêtre n'est pas devant."""
        cle = cle or titre
        if time.time() - self.dernieres_alertes.get(cle, 0) < silence:
            return
        self.dernieres_alertes[cle] = time.time()
        self.notifs.appendleft({"heure": time.strftime("%H:%M"), "titre": titre, "texte": texte, "niveau": niveau, "action": action})
        self.non_lues += 1
        self.dessiner_cloche()
        try:
            devant = self.racine.state() in ("normal", "zoomed") and self.racine.focus_displayof() is not None
        except tk.TclError:
            devant = False
        if devant:
            self.toast(titre, niveau if niveau != "info" else "info")
        elif REGLAGES.get("notifications", True) and self.icone:
            try:
                self.icone.notify(texte or titre, titre if texte else "Boîte à outils")
            except Exception:
                pass

    def dessiner_cloche(self):
        if self.non_lues:
            self.cloche.config(text=f"  {self.non_lues}", fg=TEXTE, image=icone("bell", TEXTE))
        else:
            self.cloche.config(text="", fg=GRIS, image=icone("bell", GRIS))

    def basculer_notifs(self):
        if any(nom == "notifs" for nom, _ in self.flottants):
            self.fermer_flottants()
            return
        self.fermer_flottants()
        panneau = tk.Frame(self.racine, bg=CARTE, highlightthickness=1, highlightbackground=BORD, padx=14, pady=12)
        panneau.place(relx=1.0, x=-24, y=62, anchor="ne", width=390)
        panneau.lift()
        self.flottants.append(("notifs", panneau))
        tete = tk.Frame(panneau, bg=CARTE)
        tete.pack(fill="x", pady=(0, 6))
        petit_titre(tete, "Notifications").pack(side="left")
        if self.notifs:
            vider_tout = tk.Label(tete, text="Tout effacer", bg=CARTE, fg=ACCENT, font=police(9), cursor="hand2")
            vider_tout.pack(side="right")
            vider_tout.bind("<Button-1>", lambda e: (self.notifs.clear(), self.fermer_flottants()))
        if not self.notifs:
            libelle(panneau, "Rien pour l'instant. Les alertes (surchauffe, disque plein, fin de partie...) arriveront ici.",
                    9, GRIS, largeur=350).pack(fill="x", pady=8)
        for n in list(self.notifs)[:7]:
            ligne = tk.Frame(panneau, bg=CARTE, cursor="hand2" if n["action"] else "arrow")
            ligne.pack(fill="x", pady=4)
            led(ligne, COULEUR_NIVEAU.get(n["niveau"], CYAN)).pack(side="left", anchor="n", pady=(6, 0), padx=(0, 10))
            tk.Label(ligne, text=n["heure"], bg=CARTE, fg=ETEINT, font=police(8)).pack(side="right", anchor="n")
            textes = tk.Frame(ligne, bg=CARTE)
            textes.pack(side="left", fill="x", expand=True)
            libelle(textes, n["titre"], 10, TEXTE, True, largeur=280).pack(fill="x")
            if n["texte"]:
                libelle(textes, n["texte"], 9, GRIS, largeur=280).pack(fill="x")
            if n["action"]:
                for w in [ligne, textes] + textes.winfo_children():
                    w.bind("<Button-1>", lambda e, a=n["action"]: (self.fermer_flottants(), a()))
        self.non_lues = 0
        self.dessiner_cloche()

    # ---------- recherche rapide (Ctrl+K) ----------

    def commandes(self):
        """Tout ce qu'on peut lancer depuis la recherche : [(texte affiché, fonction), ...]."""
        liste = []
        for _, nom, *_ in self.navigation.pages[1:] + self.navigation.pages[:1]:   # dans l'ordre du menu
            liste.append((f"Ouvrir : {nom}", lambda n=nom: self.aller_a(n)))
            for onglet in getattr(self.sous_pages.get(nom), "pages", {}):
                liste.append((f"Ouvrir : {nom} › {onglet}", lambda n=nom, o=onglet: self.aller_a(n, o)))
        for _, nom, *_ in getattr(self, "nav_hab", None).pages if getattr(self, "nav_hab", None) else []:
            liste.append((f"Ouvrir : Habillement › {nom}", lambda n=nom: self.aller_hab(n)))
        liste += [("Action : Habillement, nouvelle commande", lambda: (self.aller_hab("Commandes"), self.hab_form_commande())),
                  ("Action : Habillement, tout exporter pour Excel", lambda: (self.aller_hab("Récap"), self.hab_exporter())),
                  ("Action : Habillement, importer d'e-Atal", lambda: (self.aller_hab("Historique"), self.hab_form_import()))]
        liste += [
            ("Action : couper ou réactiver le micro", self.basculer_micro),
            ("Action : mode jeu (profil Jeu)", self.mode_jeu),
            ("Action : montrer ou cacher la mini-fenêtre", self.basculer_mini),
            ("Action : mettre les écrans en veille", eteindre_ecrans),
            ("Action : vérifier les mises à jour (pilotes et applis)", lambda: (self.aller_a("Santé du PC", "Mises à jour"), self.verifier_maj(), self.verifier_pilotes())),
            ("Action : analyser ce qui peut être nettoyé", lambda: (self.aller_a("Entretien", "Nettoyer"), self.analyser())),
            ("Action : chercher une mise à jour de la boîte à outils", lambda: self.verifier_maj_appli(a_la_main=True)),
            ("Action : ouvrir le dossier des journaux", self.ouvrir_dossier_appli),
            ("Action : voir les nouveautés de cette version", self.quoi_de_neuf),
            ("Action : musique, lecture / pause", lambda: touche_media("playpause")),
            ("Action : musique, morceau suivant", lambda: touche_media("suivant")),
        ]
        for nom, p in REGLAGES.get("profils", {}).items():
            liste.append((f"Profil : {nom}", lambda n=nom: self.activer_profil(n)))
        return liste

    def basculer_palette(self):
        if any(nom == "palette" for nom, _ in self.flottants):
            self.fermer_flottants()
            return
        self.fermer_flottants()
        if self.racine.state() not in ("normal", "zoomed"):   # « zoomed » = fenêtre en plein écran (agrandie)
            return
        panneau = tk.Frame(self.racine, bg=CARTE, highlightthickness=1, highlightbackground=BORD, padx=12, pady=12)
        panneau.place(relx=0.5, y=64, anchor="n", width=540)
        panneau.lift()
        self.flottants.append(("palette", panneau))
        saisie = champ(panneau, 40)
        saisie.config(font=police(12))
        saisie.pack(fill="x", ipady=6)
        liste = tk.Listbox(panneau, height=10, bg=CARTE, fg=TEXTE, selectbackground=melanger(CARTE, ACCENT, 0.3),
                           selectforeground="white", relief="flat", highlightthickness=0, font=police(11),
                           activestyle="none", exportselection=False)
        liste.pack(fill="x", pady=(8, 0))
        libelle(panneau, "Flèches pour choisir  ·  Entrée pour valider  ·  Échap pour fermer", 8, ETEINT).pack(fill="x", pady=(6, 0))
        toutes, visibles = self.commandes(), []

        def filtrer(_evt=None):
            mots = sans_accents(saisie.get()).split()
            visibles[:] = [c for c in toutes if all(m in sans_accents(c[0]) for m in mots)]
            liste.delete(0, "end")
            for texte, _ in visibles:
                liste.insert("end", "  " + texte)
            if visibles:
                liste.selection_set(0)

        def bouger(pas):
            if visibles:
                i = (liste.curselection() or (0,))[0]
                i = max(0, min(len(visibles) - 1, i + pas))
                liste.selection_clear(0, "end")
                liste.selection_set(i)
                liste.see(i)
            return "break"

        def valider(_evt=None):
            choix = liste.curselection()
            if choix and choix[0] < len(visibles):
                action = visibles[choix[0]][1]
                self.fermer_flottants()
                action()
            return "break"
        saisie.bind("<KeyRelease>", lambda e: e.keysym not in ("Up", "Down", "Return", "Escape") and filtrer())
        saisie.bind("<Down>", lambda e: bouger(1))
        saisie.bind("<Up>", lambda e: bouger(-1))
        saisie.bind("<Return>", valider)
        liste.bind("<ButtonRelease-1>", valider)
        filtrer()
        saisie.focus_set()

    def fermer_flottants(self):
        for _, panneau in self.flottants:
            panneau.destroy()
        self.flottants = []

    def clic_ailleurs(self, evt):
        """Un clic en dehors d'un panneau flottant le referme."""
        if not self.flottants:
            return
        w = evt.widget
        if w in (self.cloche,) or (isinstance(w, tk.Label) and "Rechercher" in str(w.cget("text"))):
            return
        for _, panneau in self.flottants:
            if str(w).startswith(str(panneau)):
                return
        self.fermer_flottants()

    # ---------- mini-fenêtre toujours visible ----------

    def basculer_mini(self):
        if self.mini:
            self.fermer_mini()
        else:
            self.ouvrir_mini()

    def ouvrir_mini(self, retenir=True):
        """retenir=False : ouverture automatique en jeu, sans changer le choix enregistré.
        Clic gauche maintenu : la déplacer (n'importe où, même sur le 2e écran). Clic droit : la régler."""
        if self.mini:
            return
        opacite = MINI_OPACITES.get(REGLAGES.get("mini_opacite"), MINI_OPACITES["Discrète"])
        petite = REGLAGES.get("mini_taille", "Petite") == "Petite"
        invisible = REGLAGES.get("mini_opacite") == "Fond invisible"
        fond = "#010203" if invisible else FOND   # en « Fond invisible », cette couleur devient transparente
        f = self.mini = tk.Toplevel(self.racine)
        f.overrideredirect(True)          # pas de barre de titre
        f.attributes("-topmost", True)    # toujours au-dessus des autres fenêtres
        try:
            f.attributes("-alpha", opacite)
            if invisible:
                f.attributes("-transparentcolor", fond)
        except tk.TclError:
            pass
        f.configure(bg=fond if invisible or petite else BORD)
        dedans = tk.Frame(f, bg=fond, padx=6 if petite else 12, pady=3 if petite else 7)
        dedans.pack(padx=0 if invisible or petite else 1, pady=0 if invisible or petite else 1)
        self.mini_dedans = dedans
        self.mini_valeurs, self.mini_blocs, self.mini_noms, self.mini_ordre = {}, {}, {}, None
        for cle, nom, couleur in MINI_BLOCS:
            bloc = self.mini_blocs[cle] = tk.Frame(dedans, bg=fond)
            self.mini_noms[cle] = tk.Label(bloc, text=nom, bg=fond, fg=GRIS, font=police(6 if petite else 7, True))
            self.mini_noms[cle].pack()
            self.mini_valeurs[cle] = tk.Label(bloc, text="--", bg=fond, fg=couleur, font=police(10 if petite else 14, True),
                                              width=5 if cle in ("vram", "partie", "ping", "heure") else 4)
            self.mini_valeurs[cle].pack()
        self.placer_blocs_mini()
        f.update_idletasks()
        gauche, haut, largeur, hauteur = bornes_ecrans(f)
        position = REGLAGES.get("mini_pos")
        if not (isinstance(position, list) and len(position) == 2):
            position = [f.winfo_screenwidth() - f.winfo_reqwidth() - 30, 30]
        x = max(gauche, min(int(position[0]), gauche + largeur - 40))
        y = max(haut, min(int(position[1]), haut + hauteur - 30))
        f.geometry(f"+{x}+{y}")
        prise = {}

        def attraper(evt):
            prise["x"], prise["y"] = evt.x_root - f.winfo_x(), evt.y_root - f.winfo_y()

        def glisser(evt):
            if prise:
                f.geometry(f"+{evt.x_root - prise['x']}+{evt.y_root - prise['y']}")

        def lacher(_evt):
            REGLAGES["mini_pos"] = [f.winfo_x(), f.winfo_y()]
            enregistrer_reglages()

        def survol(dessus):
            try:   # plus visible quand la souris est dessus, discrète le reste du temps
                f.attributes("-alpha", max(opacite, 0.95) if dessus else opacite)
            except tk.TclError:
                pass

        for w in [f, dedans] + [e for b in dedans.winfo_children() for e in [b] + b.winfo_children()]:
            w.bind("<Button-1>", attraper)
            w.bind("<B1-Motion>", glisser)
            w.bind("<ButtonRelease-1>", lacher)
            w.bind("<Double-Button-1>", lambda e: self.montrer())
            w.bind("<Button-3>", self.menu_mini)
        f.bind("<Enter>", lambda e: survol(True))
        f.bind("<Leave>", lambda e: survol(False))
        if retenir and not REGLAGES.get("mini_fenetre"):
            REGLAGES["mini_fenetre"] = True
            enregistrer_reglages()
        self.mini_auto = not retenir
        self.maj_mini()
        self.maj_actions_rapides()

    def menu_mini(self, evt):
        """Clic droit sur la mini-fenêtre : tout se règle d'ici, et ça s'applique tout de suite."""
        m = tk.Menu(self.mini, tearoff=0, bg=CARTE, fg=TEXTE, activebackground=ACCENT, activeforeground=FOND,
                    selectcolor=TEXTE)
        self.mini_choix = {}   # Tk oublie les cases si on ne garde pas leurs variables quelque part

        def sous_menu(titre, cle, options, defaut):
            sm = tk.Menu(m, tearoff=0, bg=CARTE, fg=TEXTE, activebackground=ACCENT, activeforeground=FOND, selectcolor=TEXTE)
            var = self.mini_choix[cle] = tk.StringVar(value=REGLAGES.get(cle, defaut))
            for o in options:
                sm.add_radiobutton(label=o, variable=var, value=o, command=lambda c=cle, v=var: self.regler_mini(c, v.get()))
            m.add_cascade(label=titre, menu=sm)

        sous_menu("Transparence", "mini_opacite", list(MINI_OPACITES), "Discrète")
        sous_menu("Taille", "mini_taille", ["Petite", "Normale"], "Petite")
        sous_menu("Disposition", "mini_sens", ["En ligne", "En colonne"], "En ligne")
        affiches = tk.Menu(m, tearoff=0, bg=CARTE, fg=TEXTE, activebackground=ACCENT, activeforeground=FOND, selectcolor=TEXTE)
        caches = set(REGLAGES.get("mini_caches") or [])
        for cle, nom, _ in MINI_BLOCS:
            visible = (REGLAGES.get("ping_mini", True) if cle == "ping" else REGLAGES.get("heure_mini", False) if cle == "heure"
                       else cle not in caches)
            var = self.mini_choix["bloc " + cle] = tk.BooleanVar(value=visible)
            affiches.add_checkbutton(label=MINI_NOMS_LONGS.get(cle, nom), variable=var,
                                     command=lambda c=cle, v=var: self.afficher_bloc_mini(c, v.get()))
        m.add_cascade(label="Chiffres affichés", menu=affiches)
        m.add_separator()
        jeu = getattr(self, "jeu_actuel", None)
        m.add_command(label=f"Notes de {jeu}" if jeu else "Notes de jeu", command=self.notes_flottantes)
        m.add_command(label="Ouvrir la boîte à outils", command=self.montrer)
        m.add_command(label="Couper / réactiver le micro", command=self.basculer_micro)
        m.add_separator()
        m.add_command(label="Fermer la mini-fenêtre", command=lambda: self.fermer_mini(retenir=not self.mini_auto))
        m.tk_popup(evt.x_root, evt.y_root)

    def regler_mini(self, cle, valeur):
        REGLAGES[cle] = valeur
        enregistrer_reglages()
        self.refaire_mini()

    def afficher_bloc_mini(self, cle, oui):
        if cle == "ping":   # le ping a son propre réglage (aussi dans Réglages > Jeux)
            REGLAGES["ping_mini"] = oui
            enregistrer_reglages()
            self.maj_mini()
            return
        if cle == "heure":   # l'heure est cachée tant qu'on ne l'a pas demandée
            REGLAGES["heure_mini"] = oui
            enregistrer_reglages()
            self.maj_mini()
            return
        caches = set(REGLAGES.get("mini_caches") or [])
        (caches.discard if oui else caches.add)(cle)
        REGLAGES["mini_caches"] = sorted(caches)
        enregistrer_reglages()
        self.maj_mini()

    def refaire_mini(self):
        """Redessine la mini-fenêtre avec les nouveaux réglages, au même endroit."""
        if not self.mini:
            return
        auto = self.mini_auto
        self.mini.destroy()
        self.mini = None
        self.ouvrir_mini(retenir=not auto)

    def placer_blocs_mini(self):
        """Montre les chiffres choisis, dans l'ordre, en ligne ou en colonne. Ne refait rien si rien n'a changé."""
        caches = set(REGLAGES.get("mini_caches") or [])
        if not REGLAGES.get("ping_mini", True):
            caches.add("ping")
        if not getattr(self, "partie", None):
            caches.add("partie")
        if not REGLAGES.get("heure_mini", False):
            caches.add("heure")
        visibles = [cle for cle, _, _ in MINI_BLOCS if cle not in caches] or ["cpu"]   # jamais une fenêtre vide
        if visibles == self.mini_ordre:
            return
        colonne = REGLAGES.get("mini_sens") == "En colonne"
        petite = REGLAGES.get("mini_taille", "Petite") == "Petite"
        for bloc in self.mini_blocs.values():
            bloc.pack_forget()
        for cle in visibles:
            if colonne:
                self.mini_blocs[cle].pack(side="top", pady=1 if petite else 3)
            else:
                self.mini_blocs[cle].pack(side="left", padx=4 if petite else 7)
        self.mini_ordre = visibles
        # Un chiffre en plus (durée de partie, heure) l'élargit : on la garde entière sur l'écran
        self.mini.update_idletasks()
        gauche, haut, largeur, hauteur = bornes_ecrans(self.mini)
        x, y = self.mini.winfo_x(), self.mini.winfo_y()
        bon_x = min(x, gauche + largeur - self.mini.winfo_reqwidth() - 4)
        bon_y = min(y, haut + hauteur - self.mini.winfo_reqheight() - 4)
        if (bon_x, bon_y) != (x, y):
            self.mini.geometry(f"+{max(gauche, bon_x)}+{max(haut, bon_y)}")

    def fermer_mini(self, retenir=True):
        if self.mini:
            self.mini.destroy()
            self.mini = None
        self.mini_auto = False
        if retenir and REGLAGES.get("mini_fenetre"):
            REGLAGES["mini_fenetre"] = False
            enregistrer_reglages()
        self.maj_actions_rapides()

    def maj_mini(self):
        if not self.mini:
            return
        m = getattr(self, "dernieres_mesures", None) or {}
        cpu, gpu, ram = m.get("cpu_temp"), m.get("gpu"), m.get("ram")
        self.mini_valeurs["cpu"].config(text=f"{cpu:.0f}°" if cpu is not None else "--",
                                        fg=ROUGE if cpu is not None and cpu >= ALERTE_CPU else CYAN)
        self.mini_valeurs["gpu"].config(text=f"{gpu[0]:.0f}°" if gpu else "--",
                                        fg=ROUGE if gpu and gpu[0] >= ALERTE_GPU else ROSE)
        self.mini_valeurs["ram"].config(text=f"{ram[0] / ram[1] * 100:.0f}%" if ram else "--")
        self.mini_valeurs["charge"].config(text=f"{gpu[1]:.0f}%" if gpu else "--")
        self.mini_valeurs["vram"].config(text=f"{gpu[2] / 1024:.1f}G".replace(".", ",") if gpu and gpu[2] else "--")
        if REGLAGES.get("ping_mini", True):
            self.demarrer_ping()
            valeur, nom, couleur, couleur_nom = etat_ping(getattr(self, "pings", None))
            self.mini_valeurs["ping"].config(text=valeur, fg=couleur)
            self.mini_noms["ping"].config(text=nom, fg=couleur_nom)
        partie = getattr(self, "partie", None)
        if partie:
            minutes = int(time.time() - partie["debut"]) // 60
            self.mini_valeurs["partie"].config(text=f"{minutes // 60}h{minutes % 60:02d}")
        if REGLAGES.get("heure_mini", False):
            self.mini_valeurs["heure"].config(text=time.strftime("%H:%M"))
        self.placer_blocs_mini()

    # ---------- icône près de l'horloge ----------

    def creer_icone(self, demander=True):
        """Crée l'icône avec pystray (+ Pillow pour dessiner l'image)."""
        if self.icone:
            return True
        try:
            import pystray
            from PIL import Image, ImageDraw
        except ImportError:
            if not demander or not messagebox.askyesno(
                    "Icône près de l'horloge",
                    "Pour se ranger près de l'horloge, il faut 2 petites librairies (pystray et Pillow).\n\n"
                    "Les installer maintenant ? (environ 30 secondes)"):
                return False
            if not installer_paquets("pystray", "pillow"):
                messagebox.showerror("Oups", "Installation ratée. Dans PowerShell :\npython -m pip install pystray pillow")
                return False
            import pystray
            from PIL import Image, ImageDraw

        try:   # le logo de l'appli s'il existe
            image = Image.open(DOSSIER_APPLI / "logo.png").convert("RGBA").resize((64, 64))
        except Exception:   # sinon on dessine une petite caisse à outils
            image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            d = ImageDraw.Draw(image)
            d.rounded_rectangle([4, 20, 60, 58], radius=8, fill=CYAN)
            d.rounded_rectangle([22, 8, 42, 24], radius=5, outline=CYAN, width=5)
            d.rectangle([4, 34, 60, 38], fill=FOND)

        envoyer = self.file_icone.put   # l'icône tourne dans un autre fil : elle passe par la file
        menu = pystray.Menu(
            pystray.MenuItem("Ouvrir", lambda: envoyer("ouvrir"), default=True),
            pystray.MenuItem("Couper / réactiver le micro", lambda: envoyer("micro_basculer")),
            pystray.MenuItem("Mini-fenêtre", lambda: envoyer("mini")),
            pystray.MenuItem("Écrans en veille", lambda: eteindre_ecrans()),
            pystray.MenuItem("Mettre à jour la boîte", lambda: envoyer("maj")),
            pystray.MenuItem("Quitter", lambda: envoyer("quitter")),
        )
        try:
            self.icone = pystray.Icon("boite_a_outils", image, "Boîte à outils de Crz", menu)
            self.icone.run_detached()
        except Exception:   # icône impossible sur ce PC : on fera sans
            self.icone = None
            return False
        return True

    def lire_file_icone(self):
        """Toutes les 200 ms, on regarde si un autre fil nous a demandé quelque chose."""
        try:
            while True:
                ordre = self.file_icone.get_nowait()
                if ordre == "ouvrir":
                    self.montrer()
                elif ordre == "quitter":
                    self.quitter()
                    return
                elif ordre == "micro_basculer":
                    self.basculer_micro()
                elif ordre == "mini":
                    self.basculer_mini()
                elif ordre == "maj":
                    self.mettre_a_jour_maintenant()
                elif isinstance(ordre, tuple) and ordre[0] == "profil":
                    self.activer_profil(ordre[1])
                elif isinstance(ordre, tuple) and ordre[0] == "micro":
                    self.afficher_micro()
        except queue.Empty:
            pass
        self.racine.after(200, self.lire_file_icone)

    def montrer(self):
        self.racine.deiconify()
        self.racine.lift()
        self.racine.focus_force()
        if getattr(self, "nouveautes_en_attente", False):
            self.nouveautes_en_attente = False
            self.racine.after(400, self.quoi_de_neuf)

    def fermer(self):
        if not REGLAGES["fermer_vers_icone"]:
            self.quitter()
        elif self.creer_icone():
            self.racine.withdraw()
        else:
            self.racine.iconify()   # pas d'icône possible : on réduit dans la barre des tâches

    def tout_enregistrer(self):
        if getattr(self, "stats_a_sauver", False):
            ecrire_json(FICHIER_STATS, self.stats)
            self.stats_a_sauver = False
        if hasattr(self, "histo"):
            self.sauver_historique()

    def arret_windows(self):
        """Windows s'éteint : on enregistre ce qui doit l'être, et on note que ce n'est pas un plantage."""
        journal("Windows ferme la session")
        self.tout_enregistrer()
        noter_arret_propre()

    def quitter(self):
        try:
            self.sauver_note_ouverte()
        except Exception as e:
            journal(f"notes : {e!r}")
        self.tout_enregistrer()
        if self.session:
            self.fin_session()   # remet le plan d'alim et les applis
        if self.icone:
            self.icone.stop()
        if getattr(self, "serveur", None):
            self.serveur.shutdown()
        self.racine.destroy()

    # ---------- mises à jour de la boîte à outils ----------

    def verifier_maj_appli(self, au_demarrage=False, a_la_main=False):
        """Regarde s'il y a une nouvelle version (au démarrage puis toutes les heures)."""
        def ensuite(infos):
            if isinstance(infos, dict):
                self.maj_dispo = infos
                self.bouton_maj_appli.changer(f"⬇ Mise à jour v{infos['version']}")
                self.bouton_maj_appli.activer(True)
                self.bouton_maj_appli.pack(side="right", padx=(8, 0))
                # Installée toute seule au démarrage, ou quand la boîte est rangée près de l'horloge
                # (fenêtre cachée) et qu'aucun jeu ne tourne : plus besoin de la quitter pour l'avoir.
                cachee = self.racine.state() in ("withdrawn", "iconic")
                if (REGLAGES.get("maj_auto", True) and not self.session and not getattr(self, "jeu_actuel", None)
                        and (au_demarrage or cachee)):
                    journal(f"Mise à jour v{infos['version']} installée toute seule ({'démarrage' if au_demarrage else 'fenêtre rangée'})")
                    self.lancer_maj_appli(sans_question=True)
                else:
                    self.tache("maj_appli", "info", f"Version {infos['version']} de la boîte à outils disponible",
                               infos.get("notes", ""), "Installer", self.lancer_maj_appli)
            elif a_la_main:
                self.toast(f"Tu as déjà la dernière version (v{VERSION})")
            if not a_la_main:
                self.racine.after(3600 * 1000, self.verifier_maj_appli)   # toutes les heures
        self.en_fond(chercher_maj, ensuite)

    def ligne_version(self, parent):
        """En bas du menu : la version, et un bouton « Mettre à jour » toujours là (un clic : vérifie et installe)."""
        ligne = tk.Frame(parent, bg=MENU)
        tk.Label(ligne, text=f"v{VERSION}", bg=MENU, fg=ETEINT, font=police(8)).pack(side="left", padx=(6, 0))
        bouton = tk.Label(ligne, text=" Mettre à jour", image=icone("refresh-cw", GRIS, 14), compound="left", bg=MENU, fg=GRIS,
                          font=police(9), cursor="hand2", padx=6, pady=3)
        bouton.pack(side="right")
        bouton.bind("<Enter>", lambda e: bouton.config(bg=SURFACE, fg=TEXTE))
        bouton.bind("<Leave>", lambda e: bouton.config(bg=MENU, fg=GRIS))
        bouton.bind("<Button-1>", lambda e: self.mettre_a_jour_maintenant())
        Bulle(bouton, "Cherche la dernière version et l'installe tout de suite (la boîte redémarre toute seule)")
        self.boutons_maj = getattr(self, "boutons_maj", []) + [bouton]
        return ligne

    def mettre_a_jour_maintenant(self):
        """Le bouton « Mettre à jour » : pas de question, on cherche et on installe s'il y a mieux."""
        if getattr(self, "maj_en_cours", False):
            return
        self.maj_en_cours = True
        for b in getattr(self, "boutons_maj", []):
            b.config(text=" Recherche…")
        self.toast("Recherche d'une mise à jour…", "info")

        def ensuite(infos):
            self.maj_en_cours = False
            for b in getattr(self, "boutons_maj", []):
                b.config(text=" Mettre à jour")
            if isinstance(infos, dict):
                self.maj_dispo = infos
                self.toast(f"Installation de la v{infos['version']}, la boîte redémarre…")
                journal(f"Mise à jour v{infos['version']} lancée avec le bouton « Mettre à jour »")
                self.lancer_maj_appli(sans_question=True)
            else:
                self.toast(f"Tu as déjà la dernière version (v{VERSION})")
        self.en_fond(chercher_maj, ensuite)

    def lancer_maj_appli(self, sans_question=False):
        infos = self.maj_dispo
        if not infos:
            return
        if not sans_question:
            notes = infos.get("notes", "")
            if not messagebox.askyesno("Mise à jour", f"Installer la version {infos['version']} ?\n\n{notes}\n\n"
                                                      "La boîte à outils va redémarrer toute seule."):
                return
        self.bouton_maj_appli.changer("⏳ Installation…")
        self.bouton_maj_appli.activer(False)

        def ensuite(erreur):
            if isinstance(erreur, Exception):
                erreur = str(erreur)
            if erreur:
                self.bouton_maj_appli.changer(f"⬇ Mise à jour v{infos['version']}")
                self.bouton_maj_appli.activer(True)
                messagebox.showerror("Mise à jour", f"Mise à jour impossible : {erreur}\nTa version actuelle continue de marcher.")
                return
            # On relance la nouvelle version, puis on ferme celle-ci
            arguments = [sys.executable, str(Path(__file__).resolve()), "--apres-maj"]
            if self.racine.state() == "withdrawn":
                arguments.append("--cache")
            journal(f"Mise à jour installée (v{infos['version']}), redémarrage : {arguments}")
            drapeaux = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            try:   # « breakaway » : la nouvelle version survit même si l'ancienne était dans un groupe de processus
                subprocess.Popen(arguments, creationflags=drapeaux | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0),
                                 close_fds=True)
            except OSError:
                subprocess.Popen(arguments, creationflags=drapeaux, close_fds=True)
            self.quitter()
        self.en_fond(lambda: installer_maj(infos), ensuite)

    # ---------- « Quoi de neuf » ----------

    def annoncer_nouveautes(self):
        """Au premier lancement d'une nouvelle version, on montre ce qui a changé."""
        if REGLAGES.get("version_vue") in (VERSION, NOUVEAUTES[0][0]):   # pas de fenêtre pour une petite correction
            return
        REGLAGES["version_vue"] = NOUVEAUTES[0][0]
        enregistrer_reglages()
        if self.racine.state() in ("normal", "zoomed"):
            self.quoi_de_neuf()
        else:   # lancée cachée : on le montrera quand tu ouvriras la fenêtre
            self.nouveautes_en_attente = True
            self.notifier(f"Boîte à outils mise à jour (v{VERSION})", "Ouvre-la pour voir les nouveautés.", "info", self.montrer)

    def quoi_de_neuf(self):
        f = tk.Toplevel(self.racine, bg=CARTE, padx=26, pady=20)
        f.title("Quoi de neuf")
        f.transient(self.racine)
        f.resizable(False, False)
        f.geometry(f"+{self.racine.winfo_rootx() + 240}+{self.racine.winfo_rooty() + 40}")   # la hauteur s'adapte au texte
        version, nom, points = NOUVEAUTES[0]
        libelle(f, f"Quoi de neuf dans la v{version}", 16, TEXTE, True).pack(fill="x")
        libelle(f, nom, 11, ACCENT, True).pack(fill="x", pady=(0, 10))
        for point in points:
            ligne = tk.Frame(f, bg=CARTE)
            ligne.pack(fill="x", pady=3)
            tk.Label(ligne, text="•", bg=CARTE, fg=ACCENT, font=police(11, True)).pack(side="left", anchor="n", padx=(0, 8))
            libelle(ligne, point, 10, largeur=520).pack(side="left", fill="x")
        libelle(f, "Astuce : chaque page a une phrase d'explication sous son titre, et Ctrl+K ouvre la recherche.",
                9, GRIS, largeur=540).pack(fill="x", pady=(12, 0))
        Bouton(f, "C'est parti", f.destroy, "principal").pack(anchor="e", pady=(14, 0))

    def verifier_stabilite(self):
        """Regarde si la boîte s'est arrêtée brutalement ces derniers jours (voir noter_demarrage)."""
        arrets = charger_json(FICHIER_ARRETS, [])
        limite = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 7 * 86400))
        recents = [a for a in arrets if isinstance(a, dict) and str(a.get("vu", "")) >= limite and a.get("version") == VERSION]
        if len(recents) >= 2:
            self.tache("stabilite", "attention", f"La boîte à outils s'est arrêtée {len(recents)} fois sans prévenir",
                       "Ces 7 derniers jours, avec cette version. Regarde le diagnostic.", "Diagnostic",
                       lambda: self.aller_a("Santé du PC", "Diagnostic"), prevenir=False)


def methode(fonction):
    """Range une fonction dans la classe BoiteAOutils.
    Ça permet d'écrire la fenêtre en plusieurs chapitres (un par page) plutôt qu'en un seul bloc énorme."""
    setattr(BoiteAOutils, fonction.__name__, fonction)
    return fonction


# =============================================================
#  ◉ ACCUEIL  -  tout le PC sur un écran
# =============================================================

NOMS_VENTILOS = {"cpu fan": "Ventilateur du processeur", "pump fan": "Pompe du watercooling",
                 "gpu fan": "Ventilateur de la carte graphique"}


def nom_ventilo(nom):
    """« CPU Fan » -> « Ventilateur du processeur », « System Fan #2 » -> « Ventilateur du boîtier 2 »..."""
    n = nom.lower().strip()
    numero = re.search(r"(\d+)\s*$", n)
    suffixe = f" {numero.group(1)}" if numero else ""
    if n.startswith("system fan") or n.startswith("chassis fan") or n.startswith("case fan"):
        return "Ventilateur du boîtier" + suffixe
    for debut, propre in NOMS_VENTILOS.items():
        if n.startswith(debut):
            return propre + suffixe
    return nom


VENTILO_LENT_RPM = 600       # en dessous (mais pas à l'arrêt), le ventilateur du processeur tourne trop doucement
VENTILO_LENT_COMMANDE = 25   # ... alors que la carte mère lui demande au moins 25 % de vitesse


def ventilo_du_processeur(ventilos):
    """Le ventilateur du processeur dans la liste de lire_tout() : celui nommé « CPU Fan »,
    sinon « Fan #1 » de la carte mère. Renvoie None s'il n'y en a pas."""
    carte_mere = [v for v in ventilos or [] if v.get("ou") == "Carte mère"]
    for nom in ("cpu fan", "fan #1"):
        for v in carte_mere:
            if str(v.get("nom", "")).strip().lower() == nom:
                return v
    return None


def ventilo_trop_lent(v):
    """True si le ventilateur tourne (plus de 0 tr/min) mais à moins de 600 tr/min alors que sa commande est d'au moins 25 %.
    Si la commande (en %) n'est pas lisible, seule la vitesse compte."""
    if not v or v.get("rpm") is None:
        return False
    commande = v.get("pct")
    return 0 < v["rpm"] < VENTILO_LENT_RPM and (commande is None or commande >= VENTILO_LENT_COMMANDE)


@methode
def page_accueil(self, cadre):
    # ----- Ligne 1 : quatre tuiles de mesures -----
    ligne1 = tk.Frame(cadre, bg=FOND)
    ligne1.pack(fill="x")
    self.tuiles = {}
    for col, (cle, titre, couleur, aide) in enumerate((
            ("cpu", "Processeur", CYAN, "Température du processeur. En jeu, 70 à 85 °C est normal pour ton i5."),
            ("gpu", "Carte graphique", ROSE, "Température de la carte graphique. En jeu, 60 à 75 °C est normal."),
            ("ram", "Mémoire", TEXTE, "La mémoire vive utilisée par tout ce qui est ouvert."),
            ("net", "Connexion", TEXTE, "Ce que ton PC télécharge et envoie en ce moment."))):
        ligne1.columnconfigure(col, weight=1, uniform="tuile")
        carte, self.tuiles[cle] = self.tuile(ligne1, titre, couleur)
        carte.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 5, 0 if col == 3 else 5))
        Bulle(carte, aide)

    # ----- Ligne 2 : graphique + (À faire, actions rapides) -----
    ligne2 = tk.Frame(cadre, bg=FOND)
    ligne2.pack(fill="both", expand=True, pady=(12, 0))
    ligne2.columnconfigure(0, weight=1)
    ligne2.rowconfigure(0, weight=1)
    graph = Carte(ligne2, padx=16, pady=14)
    graph.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
    tete = tk.Frame(graph, bg=CARTE)
    tete.pack(fill="x")
    petit_titre(tete, "Températures").pack(side="left")
    self.periode = "10 min"
    self.boutons_periode = {}
    for nom in PERIODES:
        b = tk.Label(tete, text=nom, bg=CARTE, fg=GRIS, font=police(9), padx=8, pady=2, cursor="hand2")
        b.pack(side="left", padx=(12 if nom == "10 min" else 2, 0))
        b.bind("<Button-1>", lambda e, n=nom: self.choisir_periode(n))
        self.boutons_periode[nom] = b
    self.legende_alerte = tk.Label(tete, text="", bg=CARTE, fg=GRIS, font=police(9))
    self.legende_alerte.pack(side="right")
    for texte, couleur, tirets in (("Alerte", ORANGE, (3, 3)), ("GPU", ROSE, None), ("CPU", CYAN, None)):
        if texte != "Alerte":
            tk.Label(tete, text=texte, bg=CARTE, fg=GRIS, font=police(9)).pack(side="right", padx=(0, 16))
        trait = tk.Canvas(tete, width=14, height=10, bg=CARTE, highlightthickness=0)
        trait.create_line(0, 5, 14, 5, fill=couleur, width=2, dash=tirets)
        trait.pack(side="right", padx=(0, 6))
    self.graphique = tk.Canvas(graph, bg=CARTE, height=150, width=1, highlightthickness=0)
    self.graphique.pack(fill="both", expand=True, pady=(12, 0))
    self.graphique.bind("<Configure>", lambda e: self.dessiner_graphique())
    self.charger_historique()
    self.choisir_periode("10 min")

    droite = tk.Frame(ligne2, bg=FOND, width=344)
    droite.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
    droite.pack_propagate(False)
    a_faire = Carte(droite, padx=16, pady=12)
    a_faire.pack(fill="both", expand=True)
    tete = tk.Frame(a_faire, bg=CARTE)
    tete.pack(fill="x")
    petit_titre(tete, "À faire").pack(side="left")
    self.compteur_a_faire = tk.Label(tete, text="", bg=CARTE, fg=ETEINT, font=police(9))
    self.compteur_a_faire.pack(side="right")
    self.cadre_a_faire = tk.Frame(a_faire, bg=CARTE)
    self.cadre_a_faire.pack(fill="both", expand=True, pady=(4, 0))

    actions = Carte(droite, padx=13, pady=12)
    actions.pack(side="bottom", fill="x", pady=(12, 0), before=a_faire.exterieur)   # toujours en entier ; « À faire » prend le reste
    petit_titre(actions, "Actions rapides").pack(fill="x", padx=3, pady=(0, 4))
    grille = tk.Frame(actions, bg=CARTE)
    grille.pack(fill="x")
    self.infos_actions = {}
    for i, (cle, nom_ic, titre, couleur, commande, aide) in enumerate((
            ("jeu", "gamepad-2", "Mode jeu", CYAN, self.mode_jeu, "Active le profil Jeu : plan Performances, ferme les applis choisies."),
            ("micro", "mic", "Micro", ROSE, self.basculer_micro, "Coupe ou réactive ton micro (celui choisi dans les Réglages)."),
            ("profil", "sliders-horizontal", "Profil", VIOLET, self.menu_profils, "Change de profil en un clic."),
            ("mini", "picture-in-picture-2", "Mini-fenêtre", VERT, self.basculer_mini, "Une petite fenêtre toujours visible avec les températures."),
            ("ecrans", "moon", "Écrans en veille", ORANGE, eteindre_ecrans, ""))):   # pas de bulle : le bouton dit déjà tout
        grille.columnconfigure(i % 2, weight=1, uniform="a")
        self.infos_actions[cle] = self.action_rapide(grille, nom_ic, titre, couleur, commande, i // 2, i % 2)
        if aide:
            Bulle(self.infos_actions[cle].master, aide)
    self.infos_actions["ecrans"].master.grid(columnspan=2)   # le 5e bouton prend toute la largeur
    self.infos_actions["ecrans"].config(text="Bouge la souris pour rallumer")

    # ----- Ligne 3 : disques, jeu, musique -----
    ligne3 = tk.Frame(cadre, bg=FOND)
    ligne3.pack(fill="x", pady=(12, 0))
    for col, poids in enumerate((6, 5, 6)):
        ligne3.columnconfigure(col, weight=poids, uniform="bas")
    disques = Carte(ligne3, padx=16, pady=14)
    disques.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
    tete = tk.Frame(disques, bg=CARTE)
    tete.pack(fill="x")
    petit_titre(tete, "Disques").pack(side="left")
    self.dash_disques = tk.Label(tete, text="", bg=CARTE, fg=ETEINT, font=police(9))
    self.dash_disques.pack(side="right")
    self.cadre_dash_disques = tk.Frame(disques, bg=CARTE)
    self.cadre_dash_disques.pack(fill="x", pady=(4, 0))
    self.lignes_disques = {}

    jeu = Carte(ligne3, padx=16, pady=14)
    jeu.grid(row=0, column=1, sticky="nsew", padx=5)
    petit_titre(jeu, "Jeu").pack(fill="x")
    self.dash_jeu = tk.Label(jeu, text="Aucune partie en cours", bg=CARTE, fg=GRIS, font=police(13), anchor="w")
    self.dash_jeu.pack(fill="x", pady=(4, 2))
    self.dash_semaine = tk.Label(jeu, text="", bg=CARTE, fg=ETEINT, font=police(9), anchor="w")
    self.dash_semaine.pack(fill="x")
    self.dash_top = tk.Label(jeu, text="", bg=CARTE, fg=ETEINT, font=police(9), anchor="w")
    self.dash_top.pack(fill="x")

    musique = Carte(ligne3, padx=16, pady=14)
    musique.grid(row=0, column=2, sticky="nsew", padx=(5, 0))
    petit_titre(musique, "Musique · Spotify").pack(fill="x")
    self.dash_musique = tk.Label(musique, text="Rien en lecture", bg=CARTE, fg=GRIS, font=police(11), anchor="w")
    self.dash_musique.pack(fill="x", pady=(4, 0))
    self.dash_artiste = tk.Label(musique, text="", bg=CARTE, fg=ETEINT, font=police(9), anchor="w")
    self.dash_artiste.pack(fill="x")
    boutons = tk.Frame(musique, bg=CARTE)
    boutons.pack(fill="x", pady=(8, 0))
    for col, (symbole, action, aide) in enumerate((("skip-back", "precedent", "Morceau précédent"), ("play", "playpause", "Lecture / pause"),
                                                   ("skip-forward", "suivant", "Morceau suivant"), ("volume-1", "volmoins", "Baisser le volume"),
                                                   ("volume-2", "volplus", "Monter le volume"))):
        boutons.columnconfigure(col, weight=1, uniform="m")
        b = tk.Label(boutons, image=icone(symbole, GRIS, 14), bg=SURFACE, cursor="hand2", pady=6)
        b.grid(row=0, column=col, sticky="ew", padx=2)
        b.bind("<Button-1>", lambda e, a=action: touche_media(a))
        b.bind("<Enter>", lambda e, w=b: w.config(bg=SURVOL))
        b.bind("<Leave>", lambda e, w=b: w.config(bg=SURFACE))
        Bulle(b, aide)

    self.titre_musique = None
    self.micro_coupe = None
    self.temps_disques = []
    self.max = {"cpu": 0, "gpu": 0}
    self.compte = {}                 # combien de relevés de suite un souci dure (pour ne pas alerter pour 2 secondes)
    self.ventilos_vus = {}           # vitesse max vue pour chaque ventilateur
    self.dernier_reseau = None
    self.max_down = 0
    self.depart = time.time()
    self.dessiner_a_faire()
    self.racine.after(500, self.maj_mesures)
    self.racine.after(800, self.maj_disques_dash)
    self.racine.after(90 * 1000, self.verifier_place_liberable)
    self.racine.after(120 * 1000, self.verifier_redemarrage)
    self.racine.after(1500, self.suivre_musique)
    self.racine.after(5 * 60 * 1000, self.sauver_historique_regulierement)


@methode
def tuile(self, parent, titre, couleur):
    """Une tuile de mesure : titre + état, grosse valeur + unité, détail, jauge."""
    c = Carte(parent, padx=16, pady=12)
    petit_titre(c, titre).pack(fill="x")
    ligne = tk.Frame(c, bg=CARTE)
    ligne.pack(fill="x", pady=(2, 0))
    valeur = tk.Label(ligne, text="--", bg=CARTE, fg=couleur, font=police(26))
    valeur.pack(side="left")
    unite = tk.Label(ligne, text="", bg=CARTE, fg=GRIS, font=police(11))
    unite.pack(side="left", anchor="s", pady=(0, 8), padx=(2, 0))
    etat = tk.Label(ligne, text="", bg=CARTE, fg=VERT, font=police(9))   # Normal, Chaud, Brûlant...
    etat.pack(side="right", anchor="s", pady=(0, 10))
    detail = tk.Label(c, text="", bg=CARTE, fg=ETEINT, font=police(9), anchor="w")
    detail.pack(fill="x")
    jauge = Jauge(c, couleur)
    jauge.pack(fill="x", pady=(8, 0))
    return c, {"etat": etat, "valeur": valeur, "unite": unite, "detail": detail, "jauge": jauge, "couleur": couleur}


@methode
def remplir_tuile(self, t, valeur, unite, detail, fraction, etat, couleur_etat, couleur_valeur=None, couleur_jauge=None):
    t["valeur"].config(text=valeur, fg=couleur_valeur or t["couleur"])
    t["unite"].config(text=unite)
    t["detail"].config(text=detail)
    t["etat"].config(text=espacer(etat), fg=couleur_etat)
    t["jauge"].regler(fraction, couleur_jauge or couleur_valeur or t["couleur"])


@methode
def action_rapide(self, parent, nom_icone, titre, couleur, commande, rangee, colonne):
    """Un bouton : picto + titre, et une petite ligne d'état dessous. Renvoie le label de l'état."""
    b = tk.Frame(parent, bg=SURFACE, cursor="hand2", padx=12, pady=5)
    b.grid(row=rangee, column=colonne, sticky="nsew", padx=3, pady=2)
    haut = tk.Frame(b, bg=SURFACE)
    haut.pack(fill="x")
    ic = tk.Label(haut, image=icone(nom_icone, GRIS), bg=SURFACE)
    ic.pack(side="left")
    nom = tk.Label(haut, text=titre, bg=SURFACE, fg=TEXTE, font=police(10, True))
    nom.pack(side="left", padx=(10, 0))
    info = tk.Label(b, text="", bg=SURFACE, fg=ETEINT, font=police(9), anchor="w")
    info.pack(fill="x", padx=(26, 0))

    def teinte(fond):
        for w in (b, haut, ic, nom, info):
            w.config(bg=fond)
    for w in (b, haut, ic, nom, info):
        w.bind("<Button-1>", lambda e: commande())
        w.bind("<Enter>", lambda e: teinte(SURVOL))
        w.bind("<Leave>", lambda e: teinte(SURFACE))
    return info


@methode
def maj_actions_rapides(self):
    """Met à jour la petite ligne d'état de chaque action rapide."""
    infos = getattr(self, "infos_actions", None)
    if not infos:
        return
    actif = REGLAGES.get("profil_actif")
    infos["jeu"].config(text="Activé" if actif == "Jeu" else "Profil Jeu", fg=VERT if actif == "Jeu" else ETEINT)
    infos["profil"].config(text=f"{actif or 'Aucun'}  ▾")
    infos["mini"].config(text="Affichée" if self.mini else "Cachée", fg=VERT if self.mini else ETEINT)
    coupe = getattr(self, "micro_coupe", None)
    if coupe is None:
        infos["micro"].config(text="État inconnu", fg=ETEINT)
    elif coupe:
        infos["micro"].config(text="Coupé · réactiver", fg=ROUGE)
    else:
        infos["micro"].config(text="Actif", fg=VERT)


@methode
def mode_jeu(self):
    if "Jeu" in REGLAGES.get("profils", {}):
        self.activer_profil("Jeu")
    else:
        self.aller_a("Profils")


@methode
def menu_profils(self, evt=None):
    menu = tk.Menu(self.racine, tearoff=0, bg=CARTE, fg=TEXTE, activebackground=ACCENT, activeforeground=FOND)
    for nom, p in REGLAGES.get("profils", {}).items():
        coche = "✓ " if nom == REGLAGES.get("profil_actif") else "    "
        menu.add_command(label=f"{coche}{nom}", command=lambda n=nom: self.activer_profil(n))
    menu.add_separator()
    menu.add_command(label="Modifier les profils…", command=lambda: self.aller_a("Profils"))
    x, y = self.racine.winfo_pointerxy()
    menu.tk_popup(x, y)


@methode
def dessiner_a_faire(self):
    """La carte « À faire » de l'accueil : les 3 points les plus importants, chacun avec son bouton."""
    vider(self.cadre_a_faire)
    taches = self.taches_triees()
    importantes = [t for t in taches if t["niveau"] in ("alerte", "attention")]
    if not taches:
        self.compteur_a_faire.config(text="Rien", fg=ETEINT)
        libelle(self.cadre_a_faire, "Rien à faire", 13, VERT).pack(fill="x", pady=(12, 4))
        libelle(self.cadre_a_faire, "Ton PC est en forme. Si quelque chose demande ton attention "
                                    "(mise à jour, disque plein, surchauffe...), ça s'affichera ici.", 9, GRIS,
                largeur=280).pack(fill="x")
        return
    couleur = ROUGE if any(t["niveau"] == "alerte" for t in taches) else (ORANGE if importantes else CYAN)
    self.compteur_a_faire.config(text=pluriel(f"{len(taches)} point(s)", len(taches)), fg=ETEINT)
    for t in taches[:3]:
        ligne = tk.Frame(self.cadre_a_faire, bg=CARTE)
        ligne.pack(fill="x", pady=4)
        led(ligne, COULEUR_NIVEAU.get(t["niveau"], CYAN)).pack(side="left", anchor="n", pady=(6, 0), padx=(0, 10))
        if t["action"]:
            Bouton(ligne, t["bouton"], t["action"], petit=True).pack(side="right", anchor="n", padx=(8, 0))
        libelle(ligne, t["texte"], 10, TEXTE, largeur=240).pack(side="left", fill="x", expand=True, anchor="n")
    if len(taches) > 3:
        plus = tk.Label(self.cadre_a_faire, text=pluriel(f"{len(taches) - 3} autre(s) dans le bilan  ›", len(taches) - 3), bg=CARTE, fg=ACCENT,
                        font=police(9), cursor="hand2", anchor="w")
        plus.pack(fill="x", pady=(2, 0))
        plus.bind("<Button-1>", lambda e: self.aller_a("Santé du PC", "Bilan"))


# ---------- les mesures, toutes les 2 secondes ----------

@methode
def dure(self, cle, vrai, combien):
    """Renvoie True quand `vrai` est vrai depuis `combien` relevés de suite (évite les fausses alertes)."""
    self.compte[cle] = self.compte.get(cle, 0) + 1 if vrai else 0
    return self.compte[cle] >= combien


@staticmethod
def _etat_temperature(temp, alerte):
    """Un mot simple + sa couleur pour une température."""
    if temp >= alerte:
        return "Brûlant", ROUGE
    if temp >= alerte - 10:
        return "Chaud", ORANGE
    return "Normal", VERT


BoiteAOutils.etat_temperature = _etat_temperature


@methode
def maj_mesures(self):
    def ensuite(m):
        try:
            if isinstance(m, Exception) or not m:
                m = {"gpu": None, "ram": None, "cpu_temp": None, "cpu_usage": None, "disques": [], "capteurs_ok": False,
                     "reseau": None, "ventilos": [], "temps": [], "watts": {}}
            t = self.tuiles
            refroidir = lambda: self.aller_a("Santé du PC", "Refroidissement")
            # --- Processeur ---
            if m["cpu_temp"] is not None:
                temp = m["cpu_temp"]
                self.max["cpu"] = max(self.max["cpu"], temp)
                etat, couleur = self.etat_temperature(temp, ALERTE_CPU)
                charge = f"Charge {m['cpu_usage']:.0f} % · " if m["cpu_usage"] is not None else ""
                self.remplir_tuile(t["cpu"], f"{temp:.0f}", "°C", f"{charge}max {self.max['cpu']:.0f} °C",
                                   temp / 100, etat, couleur, ROUGE if couleur == ROUGE else None)
                if self.dure("cpu_chaud", temp >= ALERTE_CPU, 5):
                    if self.tache("cpu_chaud", "alerte", f"Processeur brûlant ({temp:.0f} °C)",
                                  f"Il dépasse ton alerte de {ALERTE_CPU} °C. Vérifie le ventilateur et la pompe.", "Voir", refroidir):
                        self.racine.bell()
                elif self.dure("cpu_frais", temp < ALERTE_CPU - 3, 5):
                    self.tache_finie("cpu_chaud")
            else:
                charge = f"Charge {m['cpu_usage']:.0f} % · " if m.get("cpu_usage") is not None else ""
                self.remplir_tuile(t["cpu"], "--", "°C", charge + "capteur absent", 0, "?", GRIS, GRIS)
            # --- Carte graphique ---
            if m["gpu"]:
                temp, util, vram, watts = m["gpu"]
                self.max["gpu"] = max(self.max["gpu"], temp)
                etat, couleur = self.etat_temperature(temp, ALERTE_GPU)
                self.remplir_tuile(t["gpu"], f"{temp:.0f}", "°C", f"Charge {util} % · {watts:.0f} W",
                                   temp / 100, etat, couleur, ROUGE if couleur == ROUGE else None)
                self.vram = vram
                if self.dure("gpu_chaud", temp >= ALERTE_GPU, 5):
                    if self.tache("gpu_chaud", "alerte", f"Carte graphique brûlante ({temp:.0f} °C)",
                                  f"Elle dépasse ton alerte de {ALERTE_GPU} °C.", "Voir", refroidir):
                        self.racine.bell()
                elif self.dure("gpu_frais", temp < ALERTE_GPU - 3, 5):
                    self.tache_finie("gpu_chaud")
            else:
                self.remplir_tuile(t["gpu"], "--", "°C", "carte NVIDIA introuvable", 0, "?", GRIS, GRIS)
            # --- Mémoire ---
            if m["ram"]:
                utilise, total = m["ram"]
                pct = utilise / total * 100
                couleur = ROUGE if pct >= 90 else (ORANGE if pct >= 80 else VERT)
                vram = getattr(self, "vram", None)
                self.remplir_tuile(t["ram"], f"{utilise:.1f}".replace(".", ","), f"/ {total:.0f} Go",
                                   f"VRAM {vram / 1024:.1f} Go utilisés".replace(".", ",") if vram else "",
                                   pct / 100, f"{pct:.0f} %", couleur, couleur_jauge=VIOLET)
                if self.dure("ram_pleine", pct >= 92, 15):
                    self.tache("ram", "attention", f"Mémoire presque pleine ({pct:.0f} %)",
                               "Ferme des applis ou des onglets du navigateur pour éviter les ralentissements.", "", None)
                elif pct < 85:
                    self.tache_finie("ram")
            # --- Connexion : on compare avec le relevé d'il y a 2 s ---
            vitesse = debit(self.dernier_reseau, m.get("reseau"))
            self.dernier_reseau = m.get("reseau") or self.dernier_reseau
            if vitesse:
                down, up = vitesse
                self.max_down = max(self.max_down, down)
                self.remplir_tuile(t["net"], f"{down:.1f}".replace(".", ",") if down < 10 else f"{down:.0f}",
                                   "Mbit/s reçus", f"{up:.1f} Mbit/s envoyés".replace(".", ","),
                                   down / max(self.max_down, 50), "Active" if down + up > 0.2 else "Calme", VERT, couleur_jauge=VERT)
            elif m.get("reseau") is None:
                self.remplir_tuile(t["net"], "--", "Mbit/s", "mesure impossible", 0, "?", GRIS, GRIS)
            # --- Disques (températures) ---
            if m["disques"]:
                self.temps_disques = m["disques"]
            # --- Capteurs absents ? (on laisse 20 s au démarrage) ---
            if not m["capteurs_ok"] and time.time() - self.depart > 20:
                self.tache("capteurs", "info", "Température du processeur indisponible",
                           "Lance LibreHardwareMonitor (avec son serveur web) pour l'avoir.", "Diagnostic",
                           lambda: self.aller_a("Santé du PC", "Diagnostic"))
            elif m["capteurs_ok"]:
                self.tache_finie("capteurs")
            # --- Ventilateurs : l'un d'eux s'est-il arrêté ? ---
            for v in m.get("ventilos", []):
                cle = f"{v['ou']} / {v['nom']}"
                self.ventilos_vus[cle] = max(self.ventilos_vus.get(cle, 0), v["rpm"])
                demande = v.get("pct")
                arrete = (v["ou"] == "Carte mère" and self.ventilos_vus[cle] > 300 and v["rpm"] < 50
                          and (demande is None or demande > 20))
                if self.dure("ventilo " + cle, arrete, 5):
                    if self.tache("ventilo " + cle, "alerte", f"{nom_ventilo(v['nom'])} à l'arrêt",
                                  "Il tournait tout à l'heure et ne tourne plus. Regarde-le vite : sans lui, ça chauffe.",
                                  "Voir", refroidir):
                        self.racine.bell()
                elif not arrete:
                    self.tache_finie("ventilo " + cle)
            self.verifier_ventilo_lent(m)
            # --- Le reste de l'appli se sert de ces mesures ---
            self.dernieres_mesures = m
            self.derniere_vitesse = vitesse or getattr(self, "derniere_vitesse", None)
            cpu, gpu = m["cpu_temp"], (m["gpu"][0] if m["gpu"] else None)
            self.noter("cpu_max", cpu)
            self.noter("gpu_max", gpu)
            self.noter_partie(cpu, gpu)
            self.ajouter_historique(cpu, gpu)
            self.dessiner_graphique()
            self.maj_actions_rapides()
            self.maj_mini()
            if self.navigation.actuelle == "Santé du PC":
                self.dessiner_refroidissement()
        finally:   # même si une mesure plante, la boucle continue (l'erreur part dans le journal)
            self.racine.after(2000, self.maj_mesures)
    self.en_fond(lire_tout, ensuite)


@methode
def verifier_ventilo_lent(self, m):
    """Le ventilateur du processeur tourne-t-il trop doucement ? (5 relevés de suite, soit environ 10 s)"""
    v = ventilo_du_processeur(m.get("ventilos"))
    if v is None:
        return
    if self.dure("ventilo_lent", ventilo_trop_lent(v), 5):
        self.tache("ventilo_lent", "attention", "Ventilateur du processeur trop lent",
                   f"Il tourne à {v['rpm']:.0f} tr/min, c'est peu. Monte le minimum de ce ventilateur à 40 % "
                   "dans le BIOS ou dans MSI Center : il ne ralentira plus autant au repos.",
                   "Voir", lambda: self.aller_a("Santé du PC", "Refroidissement"))
    elif v["rpm"] is not None and v["rpm"] >= VENTILO_LENT_RPM:
        self.tache_finie("ventilo_lent")


@methode
def maj_disques_dash(self):
    """Place libre + température de chaque disque (toutes les 30 s)."""
    def ensuite(lecteurs):
        try:
            if isinstance(lecteurs, Exception):
                lecteurs = []
            temps = {}
            for modele, t, lettre in self.temps_disques:
                lettre = lettre or lettre_du_disque(modele)
                if lettre:
                    temps.setdefault(lettre, t)
            a_surveiller = 0
            seuil = int(REGLAGES.get("alerte_disque", 90)) / 100
            for lettre, total, libre in lecteurs:
                if lettre not in self.lignes_disques:
                    l = tk.Frame(self.cadre_dash_disques, bg=CARTE)
                    l.pack(fill="x", pady=2)
                    tk.Label(l, text=f"{lettre}:", bg=CARTE, fg=TEXTE, font=police(9, True), width=3, anchor="w").pack(side="left")
                    texte = tk.Label(l, text="", bg=CARTE, fg=GRIS, font=police(9), width=17, anchor="e")
                    texte.pack(side="right")
                    barre = Jauge(l, CYAN, epaisseur=4)
                    barre.pack(side="left", fill="x", expand=True, padx=(2, 8))
                    self.lignes_disques[lettre] = (barre, texte)
                barre, texte = self.lignes_disques[lettre]
                rempli = 1 - libre / total if total else 0
                temp = temps.get(lettre)
                couleur = ROUGE if rempli > 0.97 or (temp or 0) >= 70 else (ORANGE if rempli >= seuil or (temp or 0) >= 60 else NEUTRE)
                a_surveiller += couleur != NEUTRE
                texte.config(text=f"{libre / 1e9:,.0f} Go libres".replace(",", " ") + (f" · {temp:.0f} °C" if temp else ""))
                barre.regler(rempli, couleur)
                if rempli >= seuil:
                    self.tache(f"disque {lettre}", "attention", f"Disque {lettre}: presque plein",
                               f"Il reste {libre / 1e9:.0f} Go sur {total / 1e9:.0f}. Un peu de ménage ?", "Nettoyer",
                               lambda: self.aller_a("Entretien", "Nettoyer"))
                else:
                    self.tache_finie(f"disque {lettre}")
                if (temp or 0) >= 70:
                    self.tache(f"disque chaud {lettre}", "attention", f"Disque {lettre}: très chaud ({temp:.0f} °C)",
                               "Un SSD qui reste au-dessus de 70 °C s'use plus vite.", "Voir",
                               lambda: self.aller_a("Santé du PC", "Disques"))
                else:
                    self.tache_finie(f"disque chaud {lettre}")
            self.lecteurs = lecteurs
            if lecteurs and not getattr(self, "sante_disques_connue", False):
                ok = len(lecteurs) - a_surveiller
                self.dash_disques.config(text=f"{ok} sur {len(lecteurs)} en bon état", fg=ETEINT if not a_surveiller else ORANGE)
        finally:   # même si une mesure plante, la boucle continue (l'erreur part dans le journal)
            self.racine.after(30000, self.maj_disques_dash)
    self.en_fond(lecteurs_fixes, ensuite)


# ---------- le graphique et son historique ----------

@methode
def charger_historique(self):
    """self.histo[période] = liste de (heure, cpu, gpu). Les périodes longues sont gardées d'un lancement à l'autre."""
    self.histo = {nom: deque(maxlen=int(duree / pas) + 5) for nom, (duree, pas) in PERIODES.items()}
    self.seaux = {}   # pour les périodes longues : on garde le max de chaque tranche de temps
    garde = charger_json(FICHIER_HISTORIQUE, {})
    maintenant = time.time()
    for nom, (duree, _) in PERIODES.items():
        for point in garde.get(nom, []) if isinstance(garde, dict) else []:
            if isinstance(point, list) and len(point) == 3 and maintenant - duree < point[0] <= maintenant:
                self.histo[nom].append(tuple(point))


@methode
def sauver_historique(self):
    ecrire_json(FICHIER_HISTORIQUE, {nom: [list(p) for p in self.histo[nom]] for nom in ("1 h", "24 h")})


@methode
def sauver_historique_regulierement(self):
    self.sauver_historique()
    self.racine.after(5 * 60 * 1000, self.sauver_historique_regulierement)


@methode
def ajouter_historique(self, cpu, gpu):
    maintenant = time.time()
    self.histo["10 min"].append((maintenant, cpu, gpu))
    for nom in ("1 h", "24 h"):
        pas = PERIODES[nom][1]
        seau = self.seaux.setdefault(nom, [maintenant, None, None])
        for i, v in ((1, cpu), (2, gpu)):
            if v is not None:
                seau[i] = v if seau[i] is None else max(seau[i], v)
        if maintenant - seau[0] >= pas:
            self.histo[nom].append((maintenant, seau[1], seau[2]))
            self.seaux[nom] = [maintenant, None, None]


@methode
def choisir_periode(self, nom):
    self.periode = nom
    for n, b in self.boutons_periode.items():
        b.config(bg=SURFACE if n == nom else CARTE, fg=TEXTE if n == nom else GRIS)
    self.dessiner_graphique()


@methode
def dessiner_graphique(self):
    c = self.graphique
    c.delete("all")   # on efface et on redessine tout
    larg, haut = max(c.winfo_width(), 200), max(c.winfo_height(), 120)
    gauche, droite, bas, mini, maxi = 34, larg - 8, haut - 20, 20, 100
    duree, pas = PERIODES[self.periode]
    maintenant = time.time()

    def y(temp):
        temp = min(max(temp, mini), maxi)
        return bas - (temp - mini) / (maxi - mini) * (bas - 8)

    def x(instant):
        return gauche + (instant - (maintenant - duree)) / duree * (droite - gauche)

    for t in (20, 40, 60, 80, 100):   # lignes repères
        c.create_line(gauche, y(t), droite, y(t), fill="#1c1f23")
        c.create_text(gauche - 8, y(t), text=f"{t}°", fill=ETEINT, anchor="e", font=police(8))
    c.create_line(gauche, y(ALERTE_GPU), droite, y(ALERTE_GPU), fill=melanger(CARTE, ORANGE, 0.5), dash=(4, 4))
    self.legende_alerte.config(text=f"Alerte {ALERTE_GPU} °C")
    debut, milieu = {"10 min": ("-10 min", "-5 min"), "1 h": ("-1 h", "-30 min"), "24 h": ("-24 h", "-12 h")}[self.periode]
    for texte, px, ancre in ((debut, gauche, "w"), (milieu, (gauche + droite) / 2, "center"), ("maintenant", droite, "e")):
        c.create_text(px, haut - 6, text=texte, fill=ETEINT, anchor=ancre, font=police(8))
    points = [p for p in self.histo[self.periode] if p[0] >= maintenant - duree]
    for indice, couleur in ((1, CYAN), (2, ROSE)):
        morceaux, trace, avant = [], [], None
        for p in points:
            v = p[indice]
            if v is None or (avant is not None and p[0] - avant > pas * 4):   # trou dans les mesures : on coupe la ligne
                morceaux.append(trace)
                trace = []
            if v is not None:
                trace += [x(p[0]), y(v)]
                avant = p[0]
        morceaux.append(trace)
        for pts in morceaux:
            if len(pts) >= 4:
                c.create_line(pts, fill=couleur, width=2, smooth=True, capstyle="round", splinesteps=24)
        dernier = next((p for p in reversed(points) if p[indice] is not None), None)
        if dernier and maintenant - dernier[0] < pas * 4:   # un point sur la valeur actuelle
            px, py = x(dernier[0]), y(dernier[indice])
            c.create_oval(px - 4, py - 4, px + 4, py + 4, fill=couleur, outline=CARTE, width=2)
    if len(points) < 2:
        c.create_text((gauche + droite) / 2, (bas + 8) / 2, fill=ETEINT, font=police(9),
                      text="Les courbes se dessinent au fur et à mesure" if self.periode == "10 min"
                      else f"Pas encore assez de mesures sur {self.periode} : laisse la boîte à outils ouverte")


# ---------- musique + micro (toutes les 3 s) ----------

@methode
def suivre_musique(self):
    def ensuite(res):
        try:
            if not isinstance(res, Exception):
                self.titre_musique, self.micro_coupe = res
                artiste, _, morceau = (self.titre_musique or "").partition(" - ")
                self.dash_musique.config(text=(morceau or artiste or "Rien en lecture")[:34],
                                         fg=TEXTE if self.titre_musique else GRIS)
                self.dash_artiste.config(text=artiste if morceau else "")
                self.afficher_micro()
        finally:   # même si une mesure plante, la boucle continue (l'erreur part dans le journal)
            self.racine.after(3000, self.suivre_musique)
    self.en_fond(lambda: (musique_en_cours(), micro("etat")), ensuite)


@methode
def afficher_micro(self):
    self.maj_actions_rapides()


@methode
def basculer_micro(self):
    import importlib.util
    try:
        absent = importlib.util.find_spec("pycaw") is None   # on regarde juste si la librairie est là, sans la charger ici
    except (ImportError, ValueError):
        absent = False
    if absent:
        if not messagebox.askyesno("Micro", "Pour couper le micro, il faut la librairie pycaw.\n\nL'installer maintenant ?"):
            return
        if not installer_paquets("pycaw"):
            messagebox.showerror("Oups", "Installation ratée. Dans PowerShell :\npython -m pip install pycaw")
            return

    def ensuite(coupe):
        if isinstance(coupe, Exception) or coupe is None:
            self.toast("Micro introuvable : vérifie qu'il est branché (ou choisis-le dans les Réglages)", "attention")
            return
        self.micro_coupe = coupe
        self.afficher_micro()
        self.toast("Micro coupé" if coupe else "Micro réactivé", "alerte" if coupe else "ok")
    self.en_fond(lambda: micro("basculer"), ensuite)


# ---------- place libérable (une fois par jour) ----------

def mesurer_place_liberable():
    """Ce que le nettoyage pourrait récupérer, zone par zone (sans rien supprimer).
    Les mises à jour Windows sont laissées de côté : il faut l'accès administrateur pour les lire."""
    tailles = {}
    for zone in zones_nettoyage():
        if zone["cle"] == "maj":
            continue
        try:
            if zone["cle"] == "medal":
                tailles[zone["nom"]] = sum(c.stat().st_size for c in vieux_clips())
            else:
                tailles[zone["nom"]] = sum(taille_dossier(d) for d in zone["dossiers"] if d.exists())
        except OSError:
            pass
    return tailles


@methode
def verifier_place_liberable(self):
    def ensuite(tailles):
        try:
            if isinstance(tailles, Exception) or not tailles:
                return
            total = sum(tailles.values())
            if total >= float(REGLAGES.get("seuil_place", 10)) * 1024 ** 3:
                gros = sorted(tailles.items(), key=lambda z: -z[1])[:2]
                detail = " · ".join(f"{nom.split(' (')[0]} : {taille_lisible(t)}" for nom, t in gros if t)
                self.tache("place", "info", f"Tu peux libérer {taille_lisible(total)}", detail, "Nettoyer",
                           lambda: (self.aller_a("Entretien", "Nettoyer"), self.analyser()))
            else:
                self.tache_finie("place")
        finally:   # on remesure une fois par jour
            self.racine.after(24 * 3600 * 1000, self.verifier_place_liberable)
    self.en_fond(mesurer_place_liberable, ensuite)



# =============================================================
#  🔁 REDÉMARRAGE  -  « Arrêter » ne remet pas Windows à zéro, « Redémarrer » si
# =============================================================

def duree_allume():
    """Secondes depuis le dernier vrai démarrage de Windows (le démarrage rapide ne compte pas comme un redémarrage)."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_uint64
        return ctypes.windll.kernel32.GetTickCount64() / 1000
    try:
        return float(open("/proc/uptime").read().split()[0])
    except OSError:
        return 0.0


@methode
def verifier_redemarrage(self):
    try:
        jours = duree_allume() / 86400
        if jours >= float(REGLAGES.get("seuil_redemarrage", 7)):
            self.tache("redemarrage", "info", f"Pas redémarré depuis {jours:.0f} jours",
                       "« Arrêter » ne remet pas Windows à zéro : un vrai redémarrage enlève les petits ralentissements "
                       "et finit les mises à jour.", "Redémarrer", self.proposer_redemarrage)
        else:
            self.tache_finie("redemarrage")
    finally:   # on revérifie toutes les 6 heures
        self.racine.after(6 * 3600 * 1000, self.verifier_redemarrage)


@methode
def proposer_redemarrage(self):
    if getattr(self, "jeu_actuel", None):
        self.toast(f"Tu es sur {self.jeu_actuel} : redémarre plutôt après ta partie.")
        return
    if messagebox.askyesno("Redémarrer", "Redémarrer le PC maintenant ?\n\nEnregistre ce qui est ouvert avant de dire oui."):
        journal("Redémarrage demandé depuis la boîte")
        subprocess.Popen(["shutdown", "/r", "/t", "5"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


# =============================================================
#  🩺 SANTÉ DU PC  -  bilan, refroidissement, disques, mises à jour, diagnostic
# =============================================================

NOMS_TEMPERATURES = {   # (où, nom donné par LibreHardwareMonitor) -> nom clair. None = on ne l'affiche pas
    ("Processeur", "core max"): "Cœur le plus chaud du processeur",
    ("Processeur", "core average"): None,
    ("Carte graphique", "gpu core"): None,   # déjà affichée (lecture directe)
    ("Carte graphique", "gpu hot spot"): "Point le plus chaud de la carte graphique",
    ("Carte graphique", "gpu memory junction"): "Mémoire de la carte graphique",
    ("Carte mère", "system"): "Intérieur du boîtier (carte mère)",
    ("Carte mère", "vrm mos"): "Alimentation du processeur (VRM)",
    ("Carte mère", "pch"): "Puce de la carte mère (chipset)",
    ("Carte mère", "cpu"): None,
    ("Carte mère", "cpu socket"): None,
    ("Carte mère", "pcie x1"): None,
}
DOSSIER_PLUGIN = Path(APPDATA) / "Elgato" / "StreamDeck" / "Plugins" / "com.crz.capteurs.sdPlugin"

PAGE_TEST_MOUVEMENT = "https://www.testufo.com/ghosting"


def dernier_test_ram():
    """Le dernier résultat du test de mémoire de Windows (journal Système, lisible sans droits admin). None si jamais fait."""
    commande = ("Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-MemoryDiagnostics-Results'} "
                "-MaxEvents 1 -ErrorAction SilentlyContinue | Select-Object @{n='Date';e={$_.TimeCreated.ToString('yyyy-MM-dd HH:mm')}},Id,Message | "
                "ConvertTo-Json -Compress")
    sortie = subprocess.run(["powershell", "-NoProfile", "-Command", commande], capture_output=True, text=True, encoding=ENCODAGE, errors="replace",
                            timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
    return lire_test_ram(sortie)


def lire_test_ram(sortie):
    """JSON de PowerShell -> {"date": "2026-12-26 08:15", "ok": True/False/None, "texte": ...} ou None."""
    try:
        brut = json.loads(sortie) if sortie else None
    except ValueError:
        return None
    if isinstance(brut, list):
        brut = brut[0] if brut else None
    if not isinstance(brut, dict) or not brut.get("Date"):
        return None
    texte = " ".join(str(brut.get("Message") or "").split())
    bas = texte.lower()
    if any(m in bas for m in ("aucune erreur", "no errors", "n'a détecté aucune", "did not detect")):
        ok = True
    elif "erreur" in bas or "error" in bas:
        ok = False
    else:
        ok = None
    return {"date": brut["Date"], "ok": ok, "texte": texte}


def texte_test_ram(res):
    """(phrase, couleur) pour la page Santé."""
    if res is None:
        return "Aucun test de la RAM n'a encore été fait sur ce PC.", GRIS
    j, h = res["date"].split(" ") if " " in res["date"] else (res["date"], "")
    quand = "le " + "/".join(reversed(j.split("-"))) + (f" à {h}" if h else "")
    if res["ok"] is True:
        return f"Dernier test {quand} : aucune erreur, ta RAM est stable.", VERT
    if res["ok"] is False:
        return (f"Dernier test {quand} : Windows a trouvé des erreurs. Avec le XMP, essaie de monter la tension DRAM d'un cran "
                "dans le BIOS, ou de passer la RAM en 3000.", ROUGE)
    return f"Dernier test {quand} : {res['texte'][:160]}", GRIS


def diagnostic(appli):
    """Vérifie que chaque morceau de la boîte à outils est bien branché.
    Renvoie [(niveau, titre, explication), ...]. Tourne en arrière-plan : ne touche pas à l'affichage."""
    points = []
    # 1. Capteurs de température
    if lire_lhm() is not None:
        points.append(("ok", "Capteurs de température", "LibreHardwareMonitor répond : températures et ventilateurs disponibles."))
    else:
        points.append(("attention", "Capteurs de température",
                       "Aucun logiciel de capteurs ne répond. Lance LibreHardwareMonitor, puis Options > Remote Web Server > Run."))
    # 2. Carte graphique
    if lire_gpu_lhm() is not None:
        points.append(("ok", "Carte graphique", "Lue par LibreHardwareMonitor (rien de plus ne sollicite le pilote NVIDIA)."))
    elif lire_gpu_nvml() is not None:
        points.append(("ok", "Carte graphique", "Lue directement auprès du pilote NVIDIA (rapide, sans ralentir le PC)."))
    else:
        points.append(("attention", "Carte graphique", "Impossible de lire la carte NVIDIA. Vérifie que son pilote est installé."))
    # 3. Micro
    import importlib.util
    try:
        pycaw_present = importlib.util.find_spec("pycaw") is not None
    except (ImportError, ValueError):
        pycaw_present = True
    etat = micro("etat") if pycaw_present else None
    if not pycaw_present:
        points.append(("attention", "Micro", "La librairie pycaw n'est pas installée. Clique sur le bouton Micro de l'accueil pour l'installer."))
    elif etat is None:
        points.append(("attention", "Micro", "Aucun micro trouvé. Branche ton casque, ou choisis le bon micro dans Réglages > Micro."))
    else:
        nom = REGLAGES.get("micro_nom") or "micro par défaut de Windows"
        points.append(("ok", "Micro", f"Branché ({nom}), actuellement {'coupé' if etat else 'ouvert'}."))
    # 4. Icône près de l'horloge + notifications
    if appli["icone"]:
        points.append(("ok", "Icône près de l'horloge", "Active : elle sert aussi à afficher les notifications Windows."))
    else:
        points.append(("attention", "Icône près de l'horloge", "Absente (librairies pystray et Pillow) : pas de notifications Windows."))
    # 5. Serveur local
    if appli["serveur"]:
        points.append(("ok", "Liaison avec le Stream Deck", f"Le petit serveur écoute sur le port {PORT_SERVEUR}."))
    else:
        points.append(("alerte", "Liaison avec le Stream Deck",
                       f"Le port {PORT_SERVEUR} est déjà pris : une autre boîte à outils tourne peut-être déjà."))
    # 6. Plugin Stream Deck
    version = None
    try:
        version = json.loads((DOSSIER_PLUGIN / "manifest.json").read_text(encoding="utf-8")).get("Version")
    except (OSError, ValueError):
        pass
    if version and time.time() - appli["dernier_appel_local"] < 20:
        points.append(("ok", "Plugin Stream Deck", f"Installé (v{version}) et connecté : il vient de demander des mesures."))
    elif version:
        points.append(("info", "Plugin Stream Deck", f"Installé (v{version}) mais silencieux : le logiciel Stream Deck est peut-être fermé."))
    else:
        points.append(("info", "Plugin Stream Deck", "Pas installé. Tu peux l'installer depuis Réglages > Stream Deck."))
    # 7. Démarrage, mises à jour
    points.append(("ok", "Lancement au démarrage de Windows", "Activé." ) if LANCEUR_DEMARRAGE.exists() else
                  ("info", "Lancement au démarrage de Windows", "Désactivé (ça se change dans les Réglages)."))
    points.append(("ok", "Mises à jour de la boîte à outils", f"Automatiques. Version actuelle : v{VERSION}.") if REGLAGES.get("maj_auto", True) else
                  ("info", "Mises à jour de la boîte à outils", f"Manuelles. Version actuelle : v{VERSION}."))
    # 8. Stabilité
    arrets = [a for a in charger_json(FICHIER_ARRETS, []) if isinstance(a, dict)]
    limite = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 7 * 86400))
    recents = [a for a in arrets if str(a.get("vu", "")) >= limite]
    cette_version = [a for a in recents if a.get("version") == VERSION]
    if not recents:
        points.append(("ok", "Stabilité", "Aucun arrêt brutal ces 7 derniers jours."))
    elif not cette_version:
        points.append(("ok", "Stabilité", f"{len(recents)} arrêt{' brutal' if len(recents) == 1 else 's brutaux'} cette semaine, mais aucun depuis cette version."))
    else:
        points.append(("attention", "Stabilité", f"{len(cette_version)} arrêt{' brutal' if len(cette_version) == 1 else 's brutaux'} avec cette version cette semaine. "
                                                 "Les détails sont dans plantage.txt (bouton « Ouvrir le dossier »)."))
    return points


@methode
def page_sante(self, cadre):
    onglets = self.sous_pages["Santé du PC"] = Onglets(cadre)
    onglets.pack(fill="both", expand=True)
    self.etats = {}          # ce qu'on sait de chaque sujet : clé -> (niveau, phrase)
    self.temps_max = {}      # température max vue depuis le lancement, par capteur
    self.lignes_ventilos, self.lignes_temps = {}, {}

    # ----- Bilan -----
    bilan = onglets.ajouter("Bilan")
    tete = tk.Frame(bilan, bg=CARTE)
    tete.pack(fill="x", pady=(0, 8))
    self.titre_bilan = libelle(tete, "Bilan en cours...", 15, TEXTE, True)
    self.titre_bilan.pack(side="left")
    Bouton(tete, "🔄 Tout revérifier", self.tout_reverifier).pack(side="right")
    self.cadre_bilan = tk.Frame(bilan, bg=CARTE)
    self.cadre_bilan.pack(fill="x")
    self.lignes_bilan = {}
    for cle, titre, onglet in (("temperatures", "Températures", "Refroidissement"),
                               ("ventilos", "Ventilateurs et pompe", "Refroidissement"),
                               ("disques", "Disques", "Disques"),
                               ("pilote", "Pilote de la carte graphique", "Mises à jour"),
                               ("applis", "Applications et autres pilotes", "Mises à jour"),
                               ("diagnostic", "La boîte à outils elle-même", "Diagnostic")):
        ligne = tk.Frame(self.cadre_bilan, bg=CARTE)
        ligne.pack(fill="x", pady=6)
        point = led(ligne, GRIS, taille=10)
        point.pack(side="left", anchor="n", pady=(7, 0), padx=(0, 14))
        Bouton(ligne, "Voir  ›", lambda o=onglet: onglets.choisir(o), petit=True).pack(side="right")
        textes = tk.Frame(ligne, bg=CARTE)
        textes.pack(side="left", fill="x", expand=True)
        libelle(textes, titre, 11, TEXTE).pack(fill="x")
        detail = libelle(textes, "Vérification...", 9, GRIS, largeur=640)
        detail.pack(fill="x")
        self.lignes_bilan[cle] = (point, detail)
    self.cadre_autres = tk.Frame(bilan, bg=CARTE)
    self.cadre_autres.pack(fill="x", pady=(8, 0))

    # ----- Refroidissement -----
    refroid = onglets.ajouter("Refroidissement", carte=False)
    refroid.columnconfigure(0, weight=1, uniform="r")
    refroid.columnconfigure(1, weight=1, uniform="r")
    refroid.rowconfigure(0, weight=1)
    carte_v = Carte(refroid, padx=18, pady=14)
    carte_v.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
    petit_titre(carte_v, "Ventilateurs et pompe").pack(fill="x")
    self.cadre_ventilos = tk.Frame(carte_v, bg=CARTE)
    self.cadre_ventilos.pack(fill="x", pady=(6, 0))
    self.info_ventilos = libelle(carte_v, "", 9, GRIS, largeur=380)
    self.info_ventilos.pack(fill="x", pady=(8, 0))
    carte_t = Carte(refroid, padx=18, pady=14)
    carte_t.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
    petit_titre(carte_t, "Températures").pack(fill="x")
    self.cadre_temps = tk.Frame(carte_t, bg=CARTE)
    self.cadre_temps.pack(fill="x", pady=(6, 0))
    self.info_watts = libelle(carte_t, "", 9, GRIS, largeur=380)
    self.info_watts.pack(fill="x", pady=(8, 0))
    aide = Carte(refroid, padx=18, pady=10)
    aide.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
    libelle(aide, "Comment lire ces chiffres ?", 10, TEXTE, True).pack(fill="x")
    libelle(aide, "Un ventilateur se mesure en tours par minute (tr/min) : plus ça chauffe, plus il tourne vite. "
                  "La pompe du watercooling, elle, tourne toujours à fond : c'est normal. Les ventilateurs de la carte "
                  "graphique s'arrêtent quand elle est froide : c'est normal aussi. Si un ventilateur de la carte mère "
                  "s'arrête alors qu'il tournait, tu reçois une alerte.", 9, GRIS, largeur=860).pack(fill="x")

    # ----- Disques -----
    disques = onglets.ajouter("Disques")
    tete = tk.Frame(disques, bg=CARTE)
    tete.pack(fill="x")
    libelle(tete, "Santé des disques", 13, TEXTE, True).pack(side="left")
    Bouton(tete, "🔄 Revérifier", self.verifier_disques).pack(side="right")
    libelle(disques, "L'état de santé vient de Windows ; l'usure, la température et les données écrites viennent des capteurs.",
            9, GRIS, largeur=860).pack(fill="x", pady=(2, 6))
    self.cadre_disques = tk.Frame(disques, bg=CARTE)
    self.cadre_disques.pack(fill="x")

    # ----- Mises à jour -----
    maj = onglets.ajouter("Mises à jour")
    tete = tk.Frame(maj, bg=CARTE)
    tete.pack(fill="x")
    libelle(tete, "Pilote de la carte graphique", 12, TEXTE, True).pack(side="left")
    self.lien_pilote = PAGE_PILOTES_NVIDIA
    self.btn_pilote = Bouton(tete, "⬇ Télécharger", lambda: os.startfile(self.lien_pilote), "succes", petit=True)
    self.info_pilote = libelle(maj, "Vérification...", 10, GRIS)
    self.info_pilote.pack(fill="x", pady=(2, 10))

    tete = tk.Frame(maj, bg=CARTE)
    tete.pack(fill="x")
    libelle(tete, "Applications", 12, TEXTE, True).pack(side="left")
    self.btn_maj = Bouton(tete, "⬆ Mettre à jour la sélection", self.lancer_maj, "succes", petit=True)
    self.btn_maj.pack(side="right")
    self.btn_maj.activer(False)
    Bouton(tete, "🔍 Vérifier", lambda: (self.verifier_maj(), self.verifier_pilotes()), petit=True).pack(side="right", padx=8)
    self.info_maj = libelle(maj, "", 9, GRIS, largeur=860)
    self.info_maj.pack(fill="x", pady=(2, 4))
    self.liste_maj = tk.Listbox(maj, height=6, bg=CHAMP, fg=TEXTE, selectbackground=melanger(CHAMP, ACCENT, 0.3),
                                selectforeground="white", relief="flat", highlightthickness=1, highlightbackground=BORD,
                                font=police(10), activestyle="none", selectmode="extended", exportselection=False)
    self.liste_maj.pack(fill="x")

    tete = tk.Frame(maj, bg=CARTE)
    tete.pack(fill="x", pady=(12, 0))
    libelle(tete, "Autres pilotes et carte mère", 12, TEXTE, True).pack(side="left")
    Bouton(tete, "🌐 Page MSI", lambda: os.startfile(PAGE_MSI), petit=True).pack(side="right")
    Bouton(tete, "🪟 Windows Update", lambda: os.startfile("ms-settings:windowsupdate-optionalupdates"), petit=True).pack(side="right", padx=8)
    self.info_pilotes = libelle(maj, "Autres pilotes : vérification via Windows Update...", 10, GRIS, largeur=860)
    self.info_pilotes.pack(fill="x", pady=(2, 0))
    bios = version_bios()
    libelle(maj, (f"Carte mère MSI PRO B760-P : BIOS {bios[0]} du {bios[1]}. " if bios else "Carte mère MSI PRO B760-P. ") +
            "Compare avec la page MSI ; une mise à jour du BIOS n'est utile que si elle corrige un souci que tu as.",
            10, GRIS, largeur=860).pack(fill="x", pady=(4, 0))
    self.applis_maj = []

    # ----- Diagnostic -----
    diag = onglets.ajouter("Diagnostic")
    tete = tk.Frame(diag, bg=CARTE)
    tete.pack(fill="x")
    libelle(tete, "Tout est-il bien branché ?", 13, TEXTE, True).pack(side="left")
    Bouton(tete, "🔄 Revérifier", self.lancer_diagnostic, petit=True).pack(side="right")
    Bouton(tete, "📋 Copier le rapport", self.copier_diagnostic, petit=True).pack(side="right", padx=8)
    Bouton(tete, "📁 Ouvrir le dossier", self.ouvrir_dossier_appli, petit=True).pack(side="right")
    libelle(diag, "La boîte à outils s'appuie sur plusieurs morceaux. Ici tu vois d'un coup d'œil lequel manque, et quoi faire.",
            9, GRIS, largeur=860).pack(fill="x", pady=(2, 6))
    self.cadre_diagnostic = tk.Frame(diag, bg=CARTE)
    self.cadre_diagnostic.pack(fill="x")
    self.points_diagnostic = []
    tete = tk.Frame(diag, bg=CARTE)
    tete.pack(fill="x", pady=(16, 0))
    libelle(tete, "Mémoire (RAM)", 12, TEXTE, True).pack(side="left")
    Bouton(tete, "Tester la RAM", self.tester_ram, petit=True).pack(side="right")
    self.info_ram = libelle(diag, "Lecture du dernier test...", 10, GRIS, largeur=860)
    self.info_ram.pack(fill="x", pady=(2, 0))
    libelle(diag, "Le test de Windows redémarre le PC et dure 15 à 20 minutes. Il vérifie que la RAM tient avec le XMP.",
            9, ETEINT, largeur=860).pack(fill="x", pady=(2, 0))
    self.racine.after(3000, self.afficher_test_ram)
    onglets.quand_change = lambda nom: nom == "Diagnostic" and self.lancer_diagnostic()

    # ----- Souris et clavier -----
    self.onglet_clics(onglets.ajouter("Souris et clavier"))
    self.onglet_ecran(onglets.ajouter("Écran"))

    self.racine.after(3000, self.verifier_maj)
    self.racine.after(4000, self.verifier_disques)
    self.racine.after(5000, self.verifier_pilotes)
    self.racine.after(9000, self.lancer_diagnostic)
    self.dessiner_bilan()


@methode
def tout_reverifier(self):
    self.verifier_maj()
    self.verifier_pilotes()
    self.verifier_disques()
    self.lancer_diagnostic()
    self.toast("Vérification relancée : le bilan se met à jour dans quelques secondes", "info")


@methode
def dessiner_bilan(self):
    """Met à jour les 6 lignes du bilan à partir de ce qu'on sait (self.etats + les dernières mesures)."""
    if not hasattr(self, "lignes_bilan"):
        return
    m = getattr(self, "dernieres_mesures", None) or {}
    etats = dict(self.etats)
    # Températures
    cpu, gpu = m.get("cpu_temp"), (m.get("gpu") or [None])[0]
    if cpu is None and gpu is None:
        etats["temperatures"] = ("inconnu", "Pas encore de mesure.")
    else:
        mots, pire = [], "ok"
        for nom, valeur, alerte in (("processeur", cpu, ALERTE_CPU), ("carte graphique", gpu, ALERTE_GPU)):
            if valeur is not None:
                etat, couleur = self.etat_temperature(valeur, alerte)
                mots.append(f"{nom} {valeur:.0f} °C ({etat.lower()})")
                if couleur == ROUGE:
                    pire = "alerte"
        phrase = ", ".join(mots)
        etats["temperatures"] = (pire, phrase[:1].upper() + phrase[1:] + ".")
    # Ventilateurs
    ventilos = [v for v in m.get("ventilos", []) if self.ventilos_vus.get(f"{v['ou']} / {v['nom']}", 0) > 0] if hasattr(self, "ventilos_vus") else []
    arretes = [t for cle, t in self.taches.items() if cle.startswith("ventilo ")]
    if arretes:
        etats["ventilos"] = ("alerte", arretes[0]["texte"] + ". " + arretes[0]["detail"])
    elif ventilos:
        pompe = next((v for v in ventilos if v["nom"].lower().startswith("pump")), None)
        tournent = sum(1 for v in ventilos if v["rpm"] > 0)
        etats["ventilos"] = ("ok", pluriel(f"{tournent} ventilateur(s) en marche sur {len(ventilos)}", tournent) +
                             (", pompe à " + f"{pompe['rpm']:,.0f}".replace(",", " ") + " tr/min" if pompe else "") + ".")
    else:
        etats["ventilos"] = ("inconnu", "Pas de mesure : il faut LibreHardwareMonitor pour voir les ventilateurs.")
    # Applications + autres pilotes : on réunit les deux
    a, p = etats.pop("applis_seules", None), etats.pop("pilotes_wu", None)
    if a or p:
        niveaux = [x[0] for x in (a, p) if x]
        etats["applis"] = (next((n for n in ("attention", "info", "ok") if n in niveaux), "inconnu"),
                           " ".join(x[1] for x in (a, p) if x))
    for cle, (point, detail) in self.lignes_bilan.items():
        niveau, phrase = etats.get(cle, ("inconnu", "Vérification..."))
        point.colorer(COULEUR_NIVEAU.get(niveau, GRIS))
        detail.config(text=phrase)
    total = len(self.taches)   # le même nombre que dans le menu et sur l'accueil
    niveaux = {t["niveau"] for t in self.taches.values()}
    if total == 0:
        self.titre_bilan.config(text="Ton PC est en forme", fg=VERT)
    elif niveaux <= {"info"}:   # que des petites choses (une appli à mettre à jour...)
        self.titre_bilan.config(text=pluriel(f"Ton PC est en forme · {total} petite(s) chose(s) à faire, rien d'urgent", total), fg=TEXTE)
    else:
        self.titre_bilan.config(text=pluriel(f"{total} point(s) à regarder", total), fg=ROUGE if "alerte" in niveaux else ORANGE)
    # Les autres points « À faire » qui ne rentrent dans aucune ligne
    vider(self.cadre_autres)
    autres = [t for cle, t in self.taches.items()
              if not cle.startswith(("ventilo ", "cpu_chaud", "gpu_chaud", "pilote", "applis", "pilotes_wu", "sante_disque"))]
    if autres:
        petit_titre(self.cadre_autres, "Aussi à noter").pack(fill="x", pady=(6, 0))
    for t in sorted(autres, key=lambda t: ORDRE_NIVEAUX.get(t["niveau"], 9)):
        ligne_etat(self.cadre_autres, t["niveau"], t["texte"], t["detail"], t["bouton"] if t["action"] else None, t["action"])


@methode
def dessiner_refroidissement(self):
    """Met à jour les ventilateurs et les températures (appelée toutes les 2 s quand la page Santé est ouverte)."""
    m = getattr(self, "dernieres_mesures", None) or {}
    self.dessiner_bilan()
    # --- Ventilateurs ---
    caches = 0
    for v in m.get("ventilos", []):
        cle = f"{v['ou']} / {v['nom']}"
        if self.ventilos_vus.get(cle, 0) <= 0 and v["ou"] == "Carte mère":
            caches += 1   # prise vide sur la carte mère : rien n'est branché dessus
            continue
        if cle not in self.lignes_ventilos:
            ligne = tk.Frame(self.cadre_ventilos, bg=CARTE)
            ligne.pack(fill="x", pady=5)
            haut = tk.Frame(ligne, bg=CARTE)
            haut.pack(fill="x")
            libelle(haut, nom_ventilo(v["nom"]), 10, TEXTE, True).pack(side="left")
            etat = tk.Label(haut, text="", bg=CARTE, fg=VERT, font=police(8, True))
            etat.pack(side="right")
            vitesse = tk.Label(haut, text="", bg=CARTE, fg=TEXTE, font=police(10))
            vitesse.pack(side="right", padx=(0, 12))
            jauge = Jauge(ligne, CYAN, epaisseur=5)
            jauge.pack(fill="x", pady=(2, 0))
            self.lignes_ventilos[cle] = (vitesse, etat, jauge)
        vitesse, etat, jauge = self.lignes_ventilos[cle]
        maxi = max(self.ventilos_vus.get(cle, 0), 1)
        vitesse.config(text=f"{v['rpm']:,.0f} tr/min".replace(",", " "))
        fraction = (v["pct"] / 100) if v.get("pct") is not None else v["rpm"] / maxi
        if ("ventilo " + cle) in self.taches:
            etat.config(text=espacer("arrêté"), fg=ROUGE)
            jauge.regler(0.02, ROUGE)
        elif v["rpm"] <= 0:
            etat.config(text=espacer("au repos"), fg=GRIS)
            jauge.regler(0, GRIS)
        else:
            etat.config(text=espacer(f"{v['pct']:.0f} %" if v.get("pct") is not None else "tourne"), fg=VERT)
            jauge.regler(fraction, ROSE if v["ou"] == "Carte graphique" else CYAN)
    if not m.get("ventilos"):
        self.info_ventilos.config(text="Aucun ventilateur visible. Pour les voir, lance LibreHardwareMonitor "
                                       "(Options > Remote Web Server > Run). Détails dans l'onglet Diagnostic.")
    elif caches:
        self.info_ventilos.config(text=pluriel(f"{caches} prise(s) de ventilateur", caches) + " de la carte mère sans rien de branché (non affichées). "
                                       "Les ventilateurs reliés à un boîtier de contrôle séparé n'apparaissent pas ici.")
    else:
        self.info_ventilos.config(text="")
    # --- Températures ---
    liste = []
    if m.get("cpu_temp") is not None:
        liste.append(("Processeur", m["cpu_temp"], ALERTE_CPU))
    if m.get("gpu"):
        liste.append(("Carte graphique", m["gpu"][0], ALERTE_GPU))
    barrettes = [v for ou, nom, v in m.get("temps", []) if ou == "Mémoire"]
    for ou, nom, valeur in m.get("temps", []):
        propre = NOMS_TEMPERATURES.get((ou, nom.lower()), "?")
        if propre == "?" and ou == "Carte mère" and nom.lower().startswith("m2"):
            propre = "Emplacement SSD " + nom.replace("M2", "M.2")
        if propre and propre != "?":
            liste.append((propre, valeur, 95 if "Point le plus chaud" in propre else 90))
    if barrettes:
        liste.append(("Mémoire (barrette la plus chaude)", max(barrettes), 70))
    for nom, valeur, alerte in liste:
        if nom not in self.lignes_temps:
            ligne = tk.Frame(self.cadre_temps, bg=CARTE)
            ligne.pack(fill="x", pady=4)
            haut = tk.Frame(ligne, bg=CARTE)
            haut.pack(fill="x")
            libelle(haut, nom, 10, TEXTE, nom in ("Processeur", "Carte graphique")).pack(side="left")
            maxi = tk.Label(haut, text="", bg=CARTE, fg=ETEINT, font=police(8))
            maxi.pack(side="right")
            texte = tk.Label(haut, text="", bg=CARTE, fg=TEXTE, font=police(10, True))
            texte.pack(side="right", padx=(0, 10))
            jauge = Jauge(ligne, VERT, epaisseur=5)
            jauge.pack(fill="x", pady=(2, 0))
            self.lignes_temps[nom] = (texte, maxi, jauge)
        texte, maxi, jauge = self.lignes_temps[nom]
        self.temps_max[nom] = max(self.temps_max.get(nom, 0), valeur)
        couleur = self.etat_temperature(valeur, alerte)[1]
        texte.config(text=f"{valeur:.0f} °C", fg=couleur if couleur != VERT else TEXTE)
        maxi.config(text=f"max {self.temps_max[nom]:.0f}°")
        jauge.regler(valeur / 100, couleur)
    watts = m.get("watts", {})
    morceaux = [f"{nom.lower()} {valeur:.0f} W" for nom, valeur in watts.items()]
    if not watts and m.get("gpu"):
        morceaux = [f"carte graphique {m['gpu'][3]:.0f} W"]
    self.info_watts.config(text=("Consommation en ce moment : " + ", ".join(morceaux) + ".") if morceaux else "")


# ---------- mises à jour (pilote NVIDIA, applis, Windows Update) ----------

@methode
def verifier_maj(self):
    self.info_maj.config(text="Je demande à Windows quelles applis ont une mise à jour (ça peut prendre 30 s)...", fg=GRIS)

    def travail():
        installe = version_pilote_nvidia()
        try:
            dernier, lien = dernier_pilote_nvidia()
        except Exception:
            dernier, lien = None, PAGE_PILOTES_NVIDIA
        try:
            applis = applis_a_mettre_a_jour()
        except (OSError, subprocess.TimeoutExpired):
            applis = None
        return installe, dernier, lien, applis

    def ensuite(res):
        if isinstance(res, Exception):
            self.info_maj.config(text=f"Erreur : {res}", fg=ROUGE)
            return
        installe, dernier, self.lien_pilote, applis = res
        voir = lambda: self.aller_a("Santé du PC", "Mises à jour")
        self.btn_pilote.pack_forget()
        if installe and dernier:
            try:
                a_jour = float(installe) >= float(dernier)
            except ValueError:
                a_jour = installe == dernier
            if a_jour:
                self.info_pilote.config(text=f"✓ À jour (version {installe}).", fg=VERT)
                self.etats["pilote"] = ("ok", f"À jour (version {installe}).")
                self.tache_finie("pilote")
            else:
                self.info_pilote.config(text=f"Nouvelle version {dernier} disponible (tu as la {installe}). Télécharge-la, "
                                             "lance l'installation et choisis « Installation express ».", fg=ORANGE)
                self.btn_pilote.changer("⬇ Télécharger", "succes")
                self.btn_pilote.pack(side="right")
                self.etats["pilote"] = ("attention", f"Nouvelle version {dernier} disponible (tu as la {installe}).")
                self.tache("pilote", "attention", f"Nouveau pilote graphique ({dernier})",
                           "Les nouveaux pilotes améliorent souvent les jeux récents.", "Voir", voir)
        else:
            self.info_pilote.config(text=f"Version installée : {installe or 'inconnue'}. Impossible de comparer en ligne pour l'instant.", fg=GRIS)
            self.btn_pilote.changer("🌐 Page des pilotes", "discret")
            self.btn_pilote.pack(side="right")
            self.etats["pilote"] = ("inconnu", f"Version installée : {installe or 'inconnue'} (comparaison en ligne impossible).")
        self.liste_maj.delete(0, "end")
        if applis is None:
            self.info_maj.config(text="winget introuvable : il s'installe avec « Programme d'installation d'application » "
                                      "dans le Microsoft Store.", fg=GRIS)
            self.etats["applis_seules"] = ("inconnu", "Applications : winget introuvable.")
        else:
            self.applis_maj = applis
            for a in applis:
                self.liste_maj.insert("end", f"  {a['nom']}   {a['version']} → {a['dispo']}")
            if applis:
                self.info_maj.config(text=pluriel(f"{len(applis)} appli(s) à mettre à jour. ", len(applis)) + "Clique pour sélectionner "
                                          "(Ctrl+clic pour plusieurs), puis « Mettre à jour la sélection ».", fg=TEXTE)
                self.btn_maj.activer(True)
                self.etats["applis_seules"] = ("info", pluriel(f"{len(applis)} appli(s) à mettre à jour.", len(applis)))
                self.tache("applis", "info", pluriel(f"{len(applis)} appli(s) à mettre à jour", len(applis)),
                           ", ".join(a["nom"] for a in applis[:4]) + ("..." if len(applis) > 4 else ""), "Voir", voir)
            else:
                self.info_maj.config(text="✓ Toutes tes applis sont à jour.", fg=VERT)
                self.btn_maj.activer(False)
                self.etats["applis_seules"] = ("ok", "Applications à jour.")
                self.tache_finie("applis")
        self.sous_pages["Santé du PC"].pastille("Mises à jour", str(len(applis)) if applis else "")
        self.dessiner_bilan()
    self.en_fond(travail, ensuite)


@methode
def lancer_maj(self):
    choisies = [self.applis_maj[i] for i in self.liste_maj.curselection()]
    if not choisies:
        self.info_maj.config(text="Sélectionne d'abord une ou plusieurs applis dans la liste", fg=ORANGE)
        return
    noms = ", ".join(a["nom"] for a in choisies)
    if not messagebox.askyesno("Mises à jour", f"Mettre à jour : {noms} ?\n\n"
                                               "Certaines applis demanderont l'accès admin, et il vaut mieux "
                                               "les fermer avant."):
        return
    self.btn_maj.activer(False)
    self.info_maj.config(text=f"Mise à jour en cours : {noms}... (laisse tourner)", fg=TEXTE)

    def travail():
        return [(a["nom"], mettre_a_jour(a["id"])) for a in choisies]

    def ensuite(res):
        if isinstance(res, Exception):
            self.info_maj.config(text=f"Erreur : {res}", fg=ROUGE)
            return
        ok = [n for n, r in res if r]
        self.noter("maj", len(ok), "somme")
        rate = [n for n, r in res if not r]
        texte = (f"✓ À jour : {', '.join(ok)}. " if ok else "") + (f"Raté : {', '.join(rate)}." if rate else "")
        self.verifier_maj()
        self.racine.after(200, lambda: self.info_maj.config(text=texte, fg=VERT if not rate else ORANGE))
    self.en_fond(travail, ensuite)


@methode
def verifier_pilotes(self):
    def ensuite(pilotes):
        if isinstance(pilotes, Exception):
            self.info_pilotes.config(text=f"Autres pilotes : impossible de demander à Windows Update ({pilotes}).", fg=GRIS)
            self.etats["pilotes_wu"] = ("inconnu", "Autres pilotes : Windows Update ne répond pas.")
        elif pilotes:
            liste = "\n".join("   • " + p[:90] for p in pilotes[:6])
            self.info_pilotes.config(text=pluriel(f"{len(pilotes)} pilote(s) proposé(s)", len(pilotes)) + " par Windows Update "
                                          f"(dans « Mises à jour facultatives ») :\n{liste}", fg=ORANGE)
            self.etats["pilotes_wu"] = ("info", pluriel(f"{len(pilotes)} pilote(s) proposé(s) par Windows Update.", len(pilotes)))
            self.tache("pilotes_wu", "info", pluriel(f"{len(pilotes)} pilote(s) dans Windows Update", len(pilotes)), "Ils sont dans les mises à jour facultatives.",
                       "Voir", lambda: self.aller_a("Santé du PC", "Mises à jour"))
        else:
            self.info_pilotes.config(text="✓ Autres pilotes : rien de nouveau dans Windows Update.", fg=VERT)
            self.etats["pilotes_wu"] = ("ok", "Autres pilotes à jour.")
            self.tache_finie("pilotes_wu")
        self.dessiner_bilan()
    self.en_fond(pilotes_windows_update, ensuite)


# ---------- disques ----------

@methode
def verifier_disques(self):
    vider(self.cadre_disques)
    libelle(self.cadre_disques, "Analyse...", 10, GRIS).pack(anchor="w")

    def puce(parent, texte, couleur):
        # une info en texte calme ; la couleur seulement si c'est un souci
        tk.Label(parent, text=texte, bg=SURFACE, fg=couleur if couleur in (ROUGE, ORANGE) else GRIS,
                 font=police(9)).pack(side="left", padx=(0, 16))

    def ensuite(disques):
        vider(self.cadre_disques)
        if isinstance(disques, Exception) or not disques:
            libelle(self.cadre_disques, "Impossible de lire les disques (Windows n'a pas répondu).", 10, GRIS).pack(anchor="w")
            self.etats["disques"] = ("inconnu", "Impossible de lire l'état des disques.")
            self.dessiner_bilan()
            return
        nb_ok, soucis = 0, []
        for d in disques:
            probleme = d["panne"] or d["sante"] not in ("Healthy", None) or (d["vie"] is not None and d["vie"] < 20)
            fatigue = d["vie"] is not None and d["vie"] < 50
            couleur = ROUGE if probleme else (ORANGE if fatigue else VERT)
            nb_ok += not probleme
            bloc = tk.Frame(self.cadre_disques, bg=SURFACE, highlightthickness=1, highlightbackground=BORD, padx=12, pady=8)
            bloc.pack(fill="x", pady=4)
            haut = tk.Frame(bloc, bg=SURFACE)
            haut.pack(fill="x")
            led(haut, couleur, SURFACE).pack(side="left", padx=(0, 10))
            libelle(haut, d["nom"], 11, TEXTE, fond=SURFACE).pack(side="left")
            libelle(haut, f"   {d['type']} · {d['taille'] / 1e9:.0f} Go", 9, GRIS, fond=SURFACE).pack(side="left")
            puces = tk.Frame(bloc, bg=SURFACE)
            puces.pack(fill="x", pady=(6, 0))
            if probleme:
                puce(puces, "PROBLÈME : sauvegarde tes fichiers", ROUGE)
                soucis.append(d["nom"])
                self.tache("sante_disque " + d["nom"], "alerte", f"Disque {d['nom']} en mauvais état",
                           "Sauvegarde ce qui compte dessus dès que possible.", "Voir",
                           lambda: self.aller_a("Santé du PC", "Disques"))
            else:
                puce(puces, "Bon état", VERT)
                self.tache_finie("sante_disque " + d["nom"])
            if d["vie"] is not None:
                puce(puces, f"Vie restante {d['vie']:.0f} %", couleur if fatigue or probleme else CYAN)
            if d["temp"] is not None:
                puce(puces, f"{d['temp']:.0f} °C", ROUGE if d["temp"] >= 70 else (ORANGE if d["temp"] >= 60 else CYAN))
            if d["ecrit"]:
                valeur, unite = d["ecrit"]
                puce(puces, f"{valeur:,.0f} {unite} écrits".replace(",", " "), GRIS)
        self.sante_disques_connue = True
        self.dash_disques.config(text=f"{nb_ok} sur {len(disques)} en bon état", fg=ETEINT if nb_ok == len(disques) else ROUGE)
        if soucis:
            self.etats["disques"] = ("alerte", f"Problème sur : {', '.join(soucis)}. Sauvegarde tes fichiers.")
        else:
            pleins = [cle.split()[-1] for cle in self.taches if cle.startswith("disque ") and not cle.startswith("disque chaud")]
            self.etats["disques"] = (("attention", f"Disques en bon état, mais {', '.join(l + ':' for l in pleins)} presque plein.")
                                     if pleins else ("ok", pluriel(f"{len(disques)} disque(s) en bon état.", len(disques))))
        if not any(d["vie"] is not None for d in disques):
            libelle(self.cadre_disques, "Pour voir l'usure et la température des SSD, lance LibreHardwareMonitor.", 9, GRIS).pack(fill="x", pady=(4, 0))
        # La place sur chaque lecteur
        lecteurs = getattr(self, "lecteurs", [])
        if lecteurs:
            petit_titre(self.cadre_disques, "Place sur chaque lecteur").pack(fill="x", pady=(12, 2))
        for lettre, total, libre in lecteurs:
            ligne = tk.Frame(self.cadre_disques, bg=CARTE)
            ligne.pack(fill="x", pady=2)
            libelle(ligne, f"{lettre}:", 10, TEXTE, True, width=3).pack(side="left")
            libelle(ligne, f"{libre / 1e9:,.0f} Go libres sur {total / 1e9:,.0f}".replace(",", " "), 9, GRIS, width=26).pack(side="right")
            rempli = 1 - libre / total if total else 0
            j = Jauge(ligne, CYAN, epaisseur=6)
            j.pack(side="left", fill="x", expand=True, padx=8)
            j.regler(rempli, ROUGE if rempli > 0.97 else (ORANGE if rempli >= int(REGLAGES.get("alerte_disque", 90)) / 100 else NEUTRE))
        self.dessiner_bilan()
    self.en_fond(etat_disques, ensuite)


# ---------- diagnostic ----------

@methode
def lancer_diagnostic(self):
    infos = {"icone": self.icone is not None, "serveur": getattr(self, "serveur", None) is not None,
             "dernier_appel_local": getattr(self, "dernier_appel_local", 0)}

    def ensuite(points):
        if isinstance(points, Exception):
            points = [("attention", "Diagnostic impossible", str(points))]
        self.points_diagnostic = points
        vider(self.cadre_diagnostic)
        for niveau, titre, detail in points:
            ligne_etat(self.cadre_diagnostic, niveau, titre, detail)
        soucis = [p for p in points if p[0] in ("alerte", "attention")]
        if soucis:
            noms = ", ".join(p[1].lower() for p in soucis)
            self.etats["diagnostic"] = ("attention", pluriel(f"{len(soucis)} point(s) à voir : {noms}.", len(soucis)))
            self.tache("diagnostic", "attention", "Un élément de la boîte à outils n'est pas branché", noms.capitalize() + ".",
                       "Diagnostic", lambda: self.aller_a("Santé du PC", "Diagnostic"), prevenir=False)
        else:
            self.etats["diagnostic"] = ("ok", "Capteurs, micro, liaison avec le Stream Deck : tout est branché.")
            self.tache_finie("diagnostic")
        self.dessiner_bilan()
    self.en_fond(lambda: diagnostic(infos), ensuite)


@methode
def copier_diagnostic(self):
    lignes = [f"Boîte à outils v{VERSION} · Python {sys.version.split()[0]} · {time.strftime('%Y-%m-%d %H:%M')}",
              f"Fichier : {Path(__file__).resolve()}"]
    symboles = {"ok": "[OK]", "attention": "[!]", "alerte": "[!!]", "info": "[i]"}
    lignes += [f"{symboles.get(n, '[?]')} {titre} : {detail}" for n, titre, detail in self.points_diagnostic]
    self.racine.clipboard_clear()
    self.racine.clipboard_append("\n".join(lignes))
    self.toast("Rapport copié : tu peux le coller où tu veux (Ctrl+V)")


# =============================================================
#  🖱 SOURIS ET CLAVIER  -  le test du clic fantôme
# =============================================================
SEUIL_REBOND = 0.045   # s : deux appuis du même bouton plus rapprochés que ça = impossible à la main
BOUTONS_SOURIS = {1: "Clic gauche", 2: "Clic molette", 3: "Clic droit", 4: "Bouton côté 1", 5: "Bouton côté 2"}


class CompteurClics:
    """Pour chaque bouton ou touche : nombre d'appuis, clics fantômes, plus petit écart entre deux appuis."""

    def __init__(self):
        self.stats, self.dernier_appui, self.relache = {}, {}, {}

    def appui(self, nom, t):
        if self.relache.get(nom) is False:   # touche maintenue : c'est la répétition du clavier, pas un vrai appui
            return False
        s = self.stats.setdefault(nom, {"appuis": 0, "fantomes": 0, "ecart_min": None})
        s["appuis"] += 1
        fantome = False
        if nom in self.dernier_appui:
            ecart = t - self.dernier_appui[nom]
            s["ecart_min"] = ecart if s["ecart_min"] is None else min(s["ecart_min"], ecart)
            if ecart < SEUIL_REBOND:
                s["fantomes"] += 1
                fantome = True
        self.dernier_appui[nom], self.relache[nom] = t, False
        return fantome

    def relachement(self, nom):
        self.relache[nom] = True

    def verdict(self):
        malades = [n for n, s in self.stats.items() if s["fantomes"]]
        if not self.stats:
            return "Clique dans la zone ou tape sur ton clavier pour commencer.", GRIS
        if not malades:
            return "Aucun clic fantôme : tout va bien.", VERT
        return (f"Clic fantôme sur : {', '.join(malades)}. Le switch rebondit : souffle à l'air sec dedans, "
                "et si ça continue, garantie ou changement du switch."), ROUGE


@methode
def onglet_clics(self, page):
    libelle(page, "Test du clic fantôme", 13, TEXTE, True).pack(fill="x")
    libelle(page, "Ta souris double-clique toute seule ? Une touche s'écrit deux fois ? Clique normalement dans la zone avec "
                  "chaque bouton (une trentaine de fois) et tape sur les touches suspectes. Personne ne peut appuyer deux fois "
                  "en moins de 45 ms : si ça arrive, c'est un clic fantôme.", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 8))
    self.zone_clics = tk.Canvas(page, height=150, bg=SURFACE, highlightthickness=1, highlightbackground=BORD, cursor="crosshair")
    self.zone_clics.pack(fill="x")
    self.zone_clics.bind("<ButtonPress>", self.clic_test)
    self.zone_clics.bind("<ButtonRelease>", lambda e: self.compteur_clics.relachement(BOUTONS_SOURIS.get(e.num, f"Bouton {e.num}")))
    self.zone_clics.bind("<Enter>", lambda e: self.zone_clics.focus_set())   # le clavier compte quand la souris est dans la zone
    self.zone_clics.bind("<KeyPress>", self.touche_test)
    self.zone_clics.bind("<KeyRelease>", lambda e: self.compteur_clics.relachement(f"Touche {nom_touche(e)}"))
    self.tableau_clics = tk.Frame(page, bg=CARTE)
    self.tableau_clics.pack(fill="x", pady=(10, 0))
    bas = tk.Frame(page, bg=CARTE)
    bas.pack(fill="x", pady=(8, 0))
    Bouton(bas, "🔄 Recommencer", self.recommencer_test_clics, petit=True).pack(side="left")
    self.verdict_clics = libelle(bas, "", 10, GRIS, True, largeur=700)
    self.verdict_clics.pack(side="left", padx=12)
    self.recommencer_test_clics()


def nom_touche(e):
    return e.keysym.upper() if len(e.keysym) == 1 else e.keysym


@methode
def clic_test(self, e):
    fantome = self.compteur_clics.appui(BOUTONS_SOURIS.get(e.num, f"Bouton {e.num}"), time.perf_counter())
    self.zone_clics.delete("aide")
    r = 9 if fantome else 4
    self.zone_clics.create_oval(e.x - r, e.y - r, e.x + r, e.y + r, fill=ROUGE if fantome else ACCENT, width=0)
    self.afficher_test_clics()


@methode
def touche_test(self, e):
    self.compteur_clics.appui(f"Touche {nom_touche(e)}", time.perf_counter())
    self.afficher_test_clics()


@methode
def recommencer_test_clics(self):
    self.compteur_clics = CompteurClics()
    self.zone_clics.delete("all")
    self.zone_clics.update_idletasks()
    self.zone_clics.create_text(max(self.zone_clics.winfo_width(), 400) // 2, 75, text="Clique ici", fill=GRIS, font=police(12), tags="aide")
    self.afficher_test_clics()


@methode
def afficher_test_clics(self):
    vider(self.tableau_clics)
    for i, titre in enumerate(("Bouton / touche", "Appuis", "Clics fantômes", "Plus rapide")):
        libelle(self.tableau_clics, titre, 9, GRIS, True).grid(row=0, column=i, sticky="w", padx=(0, 28))
    for ligne, (nom, s) in enumerate(sorted(self.compteur_clics.stats.items(), key=lambda kv: -kv[1]["fantomes"]), start=1):
        couleur = ROUGE if s["fantomes"] else TEXTE
        ecart = f"{s['ecart_min'] * 1000:.0f} ms" if s["ecart_min"] is not None else "--"
        for i, valeur in enumerate((nom, s["appuis"], s["fantomes"], ecart)):
            libelle(self.tableau_clics, str(valeur), 10, couleur if i != 3 else GRIS, i == 2 and bool(s["fantomes"])).grid(
                row=ligne, column=i, sticky="w", padx=(0, 28))
    texte, couleur = self.compteur_clics.verdict()
    self.verdict_clics.config(text=texte, fg=couleur)


# =============================================================
#  🖥 ÉCRAN  -  tourne-t-il vraiment à sa fréquence max ? + test des pixels morts
# =============================================================
COULEURS_PIXELS = (("Noir", "#000000"), ("Blanc", "#ffffff"), ("Rouge", "#ff0000"), ("Vert", "#00ff00"), ("Bleu", "#0000ff"))


def lire_ecrans():
    """Chaque écran branché : nom, résolution, fréquence actuelle, et la plus haute possible à cette résolution."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import c_uint16, c_uint32, c_int32, c_int16, c_wchar

    class DEVMODEW(ctypes.Structure):
        _fields_ = [("nom", c_wchar * 32), ("spec", c_uint16), ("pilote", c_uint16), ("taille", c_uint16),
                    ("extra", c_uint16), ("champs", c_uint32), ("x", c_int32), ("y", c_int32), ("orientation", c_uint32),
                    ("sortie_fixe", c_uint32), ("couleur", c_int16), ("duplex", c_int16), ("resolution_y", c_int16),
                    ("tt", c_int16), ("collate", c_int16), ("formulaire", c_wchar * 32), ("log_pixels", c_uint16),
                    ("bits", c_uint32), ("largeur", c_uint32), ("hauteur", c_uint32), ("drapeaux", c_uint32),
                    ("hz", c_uint32), ("icm1", c_uint32), ("icm2", c_uint32), ("media", c_uint32), ("tramage", c_uint32),
                    ("res1", c_uint32), ("res2", c_uint32), ("pan_l", c_uint32), ("pan_h", c_uint32)]

    class DISPLAY_DEVICEW(ctypes.Structure):
        _fields_ = [("cb", c_uint32), ("nom", c_wchar * 32), ("texte", c_wchar * 128), ("etat", c_uint32),
                    ("id", c_wchar * 128), ("cle", c_wchar * 128)]

    user32 = ctypes.windll.user32
    ecrans, i = [], 0
    while True:
        carte = DISPLAY_DEVICEW(cb=ctypes.sizeof(DISPLAY_DEVICEW))
        if not user32.EnumDisplayDevicesW(None, i, ctypes.byref(carte), 0):
            break
        i += 1
        if not carte.etat & 1:                      # pas branché au bureau
            continue
        actuel = DEVMODEW(taille=ctypes.sizeof(DEVMODEW))
        if not user32.EnumDisplaySettingsW(carte.nom, -1, ctypes.byref(actuel)):
            continue
        hz_max, n, mode = actuel.hz, 0, DEVMODEW(taille=ctypes.sizeof(DEVMODEW))
        while user32.EnumDisplaySettingsW(carte.nom, n, ctypes.byref(mode)):
            if (mode.largeur, mode.hauteur) == (actuel.largeur, actuel.hauteur):
                hz_max = max(hz_max, mode.hz)
            n += 1
        moniteur = DISPLAY_DEVICEW(cb=ctypes.sizeof(DISPLAY_DEVICEW))
        nom = moniteur.texte if user32.EnumDisplayDevicesW(carte.nom, 0, ctypes.byref(moniteur), 0) else carte.nom
        ecrans.append({"nom": nom.strip() or f"Écran {len(ecrans) + 1}", "largeur": actuel.largeur,
                       "hauteur": actuel.hauteur, "hz": actuel.hz, "hz_max": hz_max})
    return ecrans


def verdict_ecran(e):
    """(phrase, couleur) pour un écran."""
    if e["hz"] + 2 < e["hz_max"]:
        return (f"Bloqué à {e['hz']} Hz alors qu'il peut aller à {e['hz_max']} Hz : tes jeux paraissent moins fluides "
                "que prévu. Règle-le dans Windows (Paramètres d'affichage avancés > Fréquence d'actualisation)."), ROUGE
    return f"À fond : {e['hz']} Hz, le maximum à cette résolution.", VERT


@methode
def onglet_ecran(self, page):
    tete = tk.Frame(page, bg=CARTE)
    tete.pack(fill="x")
    libelle(tete, "Ton écran", 13, TEXTE, True).pack(side="left")
    Bouton(tete, "🪟 Régler dans Windows", lambda: os.startfile("ms-settings:display-advanced"), petit=True).pack(side="right")
    Bouton(tete, "🔄 Vérifier", self.verifier_ecrans, petit=True).pack(side="right", padx=8)
    libelle(page, "Un écran 165 Hz réglé par erreur à 60 Hz, ça arrive souvent (nouveau câble, mise à jour du pilote) : "
                  "les jeux paraissent alors saccadés même avec beaucoup de FPS.", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 8))
    self.liste_ecrans = tk.Frame(page, bg=CARTE)
    self.liste_ecrans.pack(fill="x")
    libelle(page, "Luminosité", 13, TEXTE, True).pack(fill="x", pady=(18, 0))
    libelle(page, "Change la vraie luminosité de l'écran, comme ses boutons. Aussi sur le Stream Deck (touche « Luminosité »). "
                  "Les pourcentages se règlent dans Réglages > Général. Si rien ne bouge : active « DDC/CI » dans le menu de l'écran.",
            9, GRIS, largeur=860).pack(fill="x", pady=(2, 8))
    rangee = tk.Frame(page, bg=CARTE)
    rangee.pack(fill="x")
    for nom in AMBIANCES:
        Bouton(rangee, nom, lambda n=nom: self.bouton_luminosite(n), petit=True).pack(side="left", padx=(0, 8))
    self.info_lum = libelle(rangee, "", 10, GRIS)
    self.info_lum.pack(side="left", padx=8)
    libelle(page, "Test des pixels morts", 13, TEXTE, True).pack(fill="x", pady=(18, 0))
    libelle(page, "L'écran passe en plein écran d'une seule couleur. Cherche un point qui ne change pas. "
                  "Clic ou Espace : couleur suivante. Échap : quitter.", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 8))
    Bouton(page, "▶ Lancer le test", self.test_pixels, petit=True).pack(anchor="w")
    libelle(page, "Image en mouvement (overdrive)", 13, TEXTE, True).pack(fill="x", pady=(18, 0))
    libelle(page, "Ouvre une page de test où un OVNI défile. Dans le menu de l'écran (boutons au dos), essaie chaque cran "
                  "d'« Overdrive » ou « Temps de réponse » : garde celui où l'OVNI est net, sans traînée sombre ni halo clair. "
                  "Souvent, c'est le cran du milieu.", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 8))
    Bouton(page, "▶ Tester l'image en mouvement", lambda: os.startfile(PAGE_TEST_MOUVEMENT), petit=True).pack(anchor="w")
    self.verifier_ecrans()


@methode
def verifier_ecrans(self):
    def ensuite(ecrans):
        vider(self.liste_ecrans)
        if not ecrans:
            libelle(self.liste_ecrans, "Je n'arrive pas à lire les écrans.", 10, GRIS).pack(fill="x")
            return
        for e in ecrans:
            phrase, couleur = verdict_ecran(e)
            ligne = tk.Frame(self.liste_ecrans, bg=CARTE)
            ligne.pack(fill="x", pady=3)
            libelle(ligne, f"{e['nom']}  ·  {e['largeur']}×{e['hauteur']}", 10, TEXTE, True).pack(anchor="w")
            libelle(ligne, phrase, 10, couleur, largeur=860).pack(anchor="w")
        self.ecrans_lus = ecrans
    self.en_fond(lire_ecrans, ensuite)


@methode
def test_pixels(self):
    f = tk.Toplevel(self.racine)
    f.attributes("-fullscreen", True)
    f.attributes("-topmost", True)
    f.configure(cursor="none")
    etape = {"n": 0}
    aide = tk.Label(f, text="Clic ou Espace : couleur suivante  ·  Échap : quitter", font=police(11), bg="#000000", fg="#555555")

    def montrer():
        if etape["n"] >= len(COULEURS_PIXELS):
            f.destroy()
            return
        nom, couleur = COULEURS_PIXELS[etape["n"]]
        f.configure(bg=couleur)
        if etape["n"] == 0:
            aide.place(relx=0.5, rely=0.5, anchor="center")
        else:
            aide.place_forget()

    def suivante(_=None):
        etape["n"] += 1
        montrer()
    f.bind("<Button-1>", suivante)
    f.bind("<space>", suivante)
    f.bind("<Escape>", lambda e: f.destroy())
    aide.bind("<Button-1>", suivante)
    montrer()
    f.focus_force()
    self.fenetre_pixels = f


# =============================================================
#  🔆 LUMINOSITÉ  -  la vraie luminosité de l'écran (DDC/CI), pas un filtre
# =============================================================
AMBIANCES = ("Jour", "Soir", "Nuit")
VERROU_LUM = threading.Lock()   # un seul réglage à la fois (Stream Deck et fenêtre)


def ambiances_luminosite():
    """[(nom, %)] du plus clair au plus sombre, d'après les réglages."""
    defauts = {"Jour": 80, "Soir": 45, "Nuit": 15}
    return [(nom, int(REGLAGES.get("lum_" + nom.lower(), defauts[nom]))) for nom in AMBIANCES]


def ambiance_suivante(actuelle):
    """La première ambiance nettement plus sombre que `actuelle` (%), sinon on revient à Jour."""
    for nom, valeur in ambiances_luminosite():
        if valeur < actuelle - 2:
            return nom, valeur
    return ambiances_luminosite()[0]


def nom_ambiance(valeur):
    return min(ambiances_luminosite(), key=lambda a: abs(a[1] - valeur))[0]


def _ecrans_physiques():
    """Poignées Windows des écrans physiques (dxva2). À refermer avec DestroyPhysicalMonitor."""
    import ctypes
    from ctypes import wintypes

    class PHYSICAL_MONITOR(ctypes.Structure):
        _fields_ = [("hPhysicalMonitor", wintypes.HANDLE), ("szPhysicalMonitorDescription", ctypes.c_wchar * 128)]
    dxva2, trouves = ctypes.windll.dxva2, []
    rappel_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    def rappel(hmon, hdc, rect, param):
        n = wintypes.DWORD()
        if dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(hmon, ctypes.byref(n)) and n.value:
            tab = (PHYSICAL_MONITOR * n.value)()
            if dxva2.GetPhysicalMonitorsFromHMONITOR(hmon, n.value, tab):
                trouves.extend(m.hPhysicalMonitor for m in tab)
        return True
    ctypes.windll.user32.EnumDisplayMonitors(None, None, rappel_t(rappel), 0)
    return dxva2, trouves


def luminosite(regler=None):
    """Lit (et règle si `regler` est un %) la luminosité des écrans qui acceptent DDC/CI.
    Renvoie le % du premier écran qui répond, ou None si aucun ne répond."""
    if sys.platform != "win32":
        return None
    import ctypes
    try:
        dxva2, ecrans = _ecrans_physiques()
    except (OSError, AttributeError):
        return None
    valeur = None
    try:
        for e in ecrans:
            if regler is not None and dxva2.SetMonitorBrightness(e, int(regler)) and valeur is None:
                valeur = int(regler)
            mini, actu, maxi = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_ulong()
            if regler is None and dxva2.GetMonitorBrightness(e, ctypes.byref(mini), ctypes.byref(actu), ctypes.byref(maxi)):
                if valeur is None and maxi.value > mini.value:
                    valeur = round(100 * (actu.value - mini.value) / (maxi.value - mini.value))
    finally:
        for e in ecrans:
            dxva2.DestroyPhysicalMonitor(e)
    return valeur


@methode
def etat_luminosite(self):
    """{"valeur", "ambiance"} ou None. Lu une fois puis gardé en mémoire : DDC/CI est lent."""
    if not hasattr(self, "lum_valeur"):
        self.lum_valeur = luminosite()
    v = self.lum_valeur
    return None if v is None else {"valeur": v, "ambiance": nom_ambiance(v)}


@methode
def changer_luminosite(self, nom=None):
    """Passe à l'ambiance `nom`, ou à la suivante. Appelée par le Stream Deck (fil du serveur) ou un bouton."""
    with VERROU_LUM:
        actuel = self.etat_luminosite()
        if nom in dict(ambiances_luminosite()):
            cible = (nom, dict(ambiances_luminosite())[nom])
        else:
            cible = ambiance_suivante(actuel["valeur"] if actuel else 100)
        v = luminosite(cible[1])
        if v is None:
            return None
        self.lum_valeur = v
        return {"valeur": v, "ambiance": cible[0]}


@methode
def bouton_luminosite(self, nom):
    self.info_lum.config(text="…", fg=GRIS)

    def ensuite(res):
        if isinstance(res, dict):
            self.info_lum.config(text=f"{res['ambiance']} : {res['valeur']} %", fg=VERT)
        else:
            self.info_lum.config(text="L'écran ne répond pas : active « DDC/CI » dans son menu.", fg=ORANGE)
    self.en_fond(lambda: self.changer_luminosite(nom), ensuite)


@methode
def afficher_test_ram(self):
    def ensuite(res):
        if getattr(self, "info_ram", None) is None or not self.info_ram.winfo_exists():
            return
        texte, couleur = texte_test_ram(None if isinstance(res, Exception) else res)
        self.info_ram.config(text=texte, fg=couleur)
    self.en_fond(dernier_test_ram, ensuite)


@methode
def tester_ram(self):
    if getattr(self, "jeu_actuel", None):
        return self.toast(f"Tu es sur {self.jeu_actuel} : lance le test après ta partie.")
    if not messagebox.askyesno("Tester la RAM",
                               "Windows va te proposer de redémarrer pour tester la RAM (15 à 20 minutes, écran bleu de test).\n\n"
                               "Enregistre ce que tu as en cours avant. Le résultat s'affichera ici au retour sur Windows.\n\n"
                               "Ouvrir l'outil de test ?"):
        return
    try:
        os.startfile("mdsched.exe")
    except (AttributeError, OSError):
        self.toast("Impossible d'ouvrir l'outil de test de Windows", "attention")


# =============================================================
#  🎮 JEUX  -  lancer une partie, temps de jeu, résumé des sessions
# =============================================================

def quand_lisible(instant):
    """« aujourd'hui 21:04 », « hier 18:30 », « 12 nov. 20:15 »."""
    t, maintenant = time.localtime(instant), time.localtime()
    heure = f"{t.tm_hour:02d}:{t.tm_min:02d}"
    if (t.tm_year, t.tm_yday) == (maintenant.tm_year, maintenant.tm_yday):
        return f"aujourd'hui {heure}"
    hier = time.localtime(time.time() - 86400)
    if (t.tm_year, t.tm_yday) == (hier.tm_year, hier.tm_yday):
        return f"hier {heure}"
    return f"{t.tm_mday} {MOIS[t.tm_mon - 1]} {heure}"


@methode
def page_jeux(self, cadre):
    onglets = self.sous_pages["Jeux"] = Onglets(cadre)
    onglets.pack(fill="both", expand=True)
    self.temps = charger_temps()
    self.sessions = charger_json(FICHIER_SESSIONS, [])
    if not isinstance(self.sessions, list):
        self.sessions = []
    self.jeux = {}
    self.partie = None   # la partie en cours : {"jeu", "debut", "cpu_max", "gpu_max"}
    self.jeu_actuel, self.debut_jeu, self.dernier_releve = None, None, time.time()

    # ----- Jouer -----
    jouer = onglets.ajouter("Jouer", carte=False)
    jouer.columnconfigure(0, weight=1)
    jouer.rowconfigure(0, weight=1)
    liste = Carte(jouer, padx=16, pady=14)
    liste.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
    tete = tk.Frame(liste, bg=CARTE)
    tete.pack(fill="x", pady=(0, 6))
    libelle(tete, "Tes jeux", 13, TEXTE, True).pack(side="left")
    Bouton(tete, "🔄 Actualiser", self.charger_jeux, petit=True).pack(side="right")
    self.liste_jeux = ttk.Treeview(liste, columns=("jeu", "temps", "quand"), show="headings", height=12, selectmode="browse")
    for col, titre, larg, ancre in (("jeu", "Jeu", 250, "w"), ("temps", "Temps de jeu", 110, "e"), ("quand", "Dernière partie", 130, "e")):
        self.liste_jeux.heading(col, text=titre, anchor=ancre)
        self.liste_jeux.column(col, width=larg, anchor=ancre)
    self.liste_jeux.pack(fill="both", expand=True)
    self.liste_jeux.bind("<Double-1>", lambda e: self.lancer())
    self.info_liste_jeux = libelle(liste, "", 9, GRIS)
    self.info_liste_jeux.pack(fill="x", pady=(6, 0))

    session = Carte(jouer, padx=16, pady=14)
    session.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
    session.exterieur.config(width=320)
    session.exterieur.grid_propagate(False)
    session.exterieur.pack_propagate(False)
    libelle(session, "Session gaming", 13, TEXTE, True).pack(fill="x")
    libelle(session, "Choisis un jeu à gauche, puis lance la session. Voilà ce qui se passe :", 9, GRIS, largeur=280).pack(fill="x", pady=(2, 8))
    self.cadre_etapes = tk.Frame(session, bg=CARTE)
    self.cadre_etapes.pack(fill="x")
    self.btn_lancer = Bouton(session, "🚀 Lancer la session", self.lancer, "principal")
    self.btn_lancer.pack(fill="x", pady=(12, 4))
    self.btn_fini = Bouton(session, "✅ J'ai fini de jouer", self.fin_session)
    self.btn_fini.pack(fill="x")
    self.btn_fini.activer(False)
    self.info_gaming = libelle(session, "", 9, GRIS, largeur=280)
    self.info_gaming.pack(fill="x", pady=(10, 0))
    self.dessiner_etapes()

    # ----- Temps de jeu -----
    temps = onglets.ajouter("Temps de jeu")
    self.info_jeu_actuel = libelle(temps, "", 12, GRIS, True)
    self.info_jeu_actuel.pack(fill="x")
    self.info_totaux = libelle(temps, "", 10, TEXTE)
    self.info_totaux.pack(fill="x", pady=(2, 8))
    petit_titre(temps, "Par jeu, sur les 7 derniers jours").pack(fill="x")
    self.graph_jeux = tk.Canvas(temps, bg=CARTE, height=170, highlightthickness=0)
    self.graph_jeux.pack(fill="x", pady=(4, 10))
    petit_titre(temps, "Par jour").pack(fill="x")
    self.graph_jours = tk.Canvas(temps, bg=CARTE, height=130, highlightthickness=0)
    self.graph_jours.pack(fill="x", pady=4)
    libelle(temps, "Le temps est compté tant que la boîte à outils tourne (même rangée près de l'horloge).", 9, GRIS).pack(fill="x", pady=(6, 0))
    self.graph_jeux.bind("<Configure>", lambda e: self.afficher_temps())
    self.graph_jours.bind("<Configure>", lambda e: self.afficher_temps())

    # ----- Sessions -----
    sessions = onglets.ajouter("Sessions")
    libelle(sessions, "Tes dernières parties", 13, TEXTE, True).pack(fill="x")
    libelle(sessions, "À la fin de chaque partie, la boîte à outils note sa durée et les températures les plus hautes atteintes. "
                      "Pratique pour repérer un jeu qui fait trop chauffer le PC.", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 8))
    self.liste_sessions = ttk.Treeview(sessions, columns=("jeu", "quand", "duree", "cpu", "gpu"), show="headings", height=14, selectmode="none")
    for col, titre, larg, ancre in (("jeu", "Jeu", 260, "w"), ("quand", "Quand", 160, "w"), ("duree", "Durée", 100, "e"),
                                    ("cpu", "Processeur max", 130, "e"), ("gpu", "Carte graphique max", 150, "e")):
        self.liste_sessions.heading(col, text=titre, anchor=ancre)
        self.liste_sessions.column(col, width=larg, anchor=ancre)
    self.liste_sessions.pack(fill="both", expand=True)
    self.info_sessions = libelle(sessions, "", 9, GRIS)
    self.info_sessions.pack(fill="x", pady=(6, 0))
    # ----- Notes -----
    self.onglet_notes(onglets.ajouter("Notes"))
    # ----- Best-of -----
    self.onglet_best_of(onglets.ajouter("Best-of"))

    def onglet_change(nom):
        if nom == "Best-of" and not self.bestof_charge:
            self.charger_clips()
        elif nom == "Notes":
            self.remplir_liste_notes()
    onglets.quand_change = onglet_change

    self.afficher_sessions()
    self.charger_jeux()
    self.racine.after(1500, self.suivre_jeu)


@methode
def dessiner_etapes(self):
    """La liste « voilà ce qui se passe » de la session gaming, d'après tes réglages."""
    vider(self.cadre_etapes)
    etapes = []
    if APPS_A_FERMER:
        etapes.append("Ferme " + ", ".join(a.replace(".exe", "") for a in APPS_A_FERMER))
    if REGLAGES["mode_performances"]:
        etapes.append("Passe Windows en mode Performances")
    etapes += ["Ouvre Discord", "Lance le jeu avec Steam", "À la fin : remet tout comme avant"]
    for texte in etapes:
        ligne = tk.Frame(self.cadre_etapes, bg=CARTE)
        ligne.pack(fill="x", pady=2)
        tk.Label(ligne, text="✓", bg=CARTE, fg=VERT, font=police(10, True)).pack(side="left", padx=(0, 8))
        libelle(ligne, texte, 10, largeur=250).pack(side="left", fill="x")
    lien = tk.Label(self.cadre_etapes, text="Changer ces réglages  ›", bg=CARTE, fg=ACCENT, font=police(9), cursor="hand2", anchor="w")
    lien.pack(fill="x", pady=(6, 0))
    lien.bind("<Button-1>", lambda e: self.aller_a("Réglages", "Jeux"))


@methode
def charger_jeux(self):
    def ensuite(jeux):
        if isinstance(jeux, Exception) or not jeux:
            jeux = JEUX_SECOURS
            self.info_liste_jeux.config(text="Steam introuvable : voici une liste de secours. Double-clic sur un jeu pour le lancer.")
        else:
            self.info_liste_jeux.config(text=f"{len(jeux)} jeux Steam installés. Double-clic sur un jeu pour lancer la session.")
        self.jeux = jeux
        self.remplir_liste_jeux()
        self.remplir_liste_notes()
    self.en_fond(jeux_steam, ensuite)


@methode
def remplir_liste_jeux(self):
    totaux, derniers = {}, {}
    for jour, parties in self.temps.items():
        for jeu, sec in parties.items():
            totaux[jeu] = totaux.get(jeu, 0) + sec
            derniers[jeu] = max(derniers.get(jeu, ""), jour)
    choix = self.liste_jeux.selection()
    self.liste_jeux.delete(*self.liste_jeux.get_children())
    for nom in self.jeux:
        jour = derniers.get(nom)
        quand = time.strftime("%d/%m/%Y", time.strptime(jour, "%Y-%m-%d")) if jour else "jamais"
        self.liste_jeux.insert("", "end", iid=nom, values=(nom, duree_lisible(totaux[nom]) if nom in totaux else "-", quand))
    garder = choix[0] if choix and choix[0] in self.jeux else next(iter(self.jeux), None)
    if garder:
        self.liste_jeux.selection_set(garder)


@methode
def lancer(self):
    choix = self.liste_jeux.selection()
    if not choix or self.session:
        return
    jeu = choix[0]
    self.btn_lancer.activer(False)
    self.info_gaming.config(text="Préparation...", fg=GRIS)

    def travail():
        session = {"jeu": jeu, "applis": {}, "plan": None}
        # 1) On note où sont les applis, puis on les ferme
        chemins = chemins_applis(APPS_A_FERMER)
        for exe, chemin in chemins.items():
            res = subprocess.run(["taskkill", "/IM", exe, "/F"], capture_output=True,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if res.returncode == 0:
                session["applis"][exe] = chemin
        # 2) Plan d'alimentation Performances
        if REGLAGES["mode_performances"]:
            avant = plan_actif()
            if avant and activer_plan("SCHEME_MIN"):
                session["plan"] = avant
        # 3) Discord + le jeu
        discord = Path(LOCALAPPDATA) / "Discord" / "Update.exe"
        if discord.exists():
            subprocess.Popen([str(discord), "--processStart", "Discord.exe"])
        os.startfile(f"steam://rungameid/{self.jeux[jeu]}")
        return session

    def ensuite(session):
        if isinstance(session, Exception):
            self.info_gaming.config(text=f"Erreur : {session}", fg=ROUGE)
            self.btn_lancer.activer(True)
            return
        self.session = session
        fermees = ", ".join(session["applis"]) or "aucune"
        perf = "mode Performances activé" if session["plan"] else "plan d'alimentation inchangé"
        self.info_gaming.config(text=f"{jeu} se lance. Applis fermées : {fermees}. {perf.capitalize()}. Bon jeu", fg=TEXTE)
        self.btn_fini.activer(True)
    self.en_fond(travail, ensuite)


@methode
def fin_session(self):
    if not self.session:
        return
    for exe, chemin in self.session["applis"].items():
        if Path(chemin).exists():
            subprocess.Popen([chemin])
    if self.session["plan"]:
        activer_plan(self.session["plan"])   # on remet ton plan d'avant
    self.session = None
    try:
        self.info_gaming.config(text="Tout est remis comme avant (applis et plan d'alimentation).", fg=GRIS)
        self.btn_fini.activer(False)
        self.btn_lancer.activer(True)
    except tk.TclError:
        pass   # la fenêtre est en train de se fermer


# ---------- suivi : quel jeu tourne ? ----------

@methode
def suivre_jeu(self):
    """Toutes les 20 s : quel jeu tourne ? On ajoute le temps écoulé à ce jeu, et on repère le début et la fin des parties."""
    def ensuite(jeu):
        try:
            maintenant = time.time()
            ecoule = min(maintenant - self.dernier_releve, 60)   # max 60 s (si le PC était en veille)
            self.dernier_releve = maintenant
            if isinstance(jeu, Exception):
                jeu = None
            if jeu and jeu == self.jeu_actuel:
                jour = time.strftime("%Y-%m-%d")
                self.temps.setdefault(jour, {})
                self.temps[jour][jeu] = self.temps[jour].get(jeu, 0) + ecoule
                ecrire_json(FICHIER_TEMPS, self.temps)
            if jeu != self.jeu_actuel:
                if self.jeu_actuel:
                    self.fin_partie()
                self.jeu_actuel, self.debut_jeu = jeu, maintenant
                if jeu:
                    self.debut_partie(jeu)
            self.afficher_temps()
        finally:   # même si une mesure plante, la boucle continue (l'erreur part dans le journal)
            self.racine.after(20 * 1000, self.suivre_jeu)
    self.en_fond(lambda: jeu_en_cours(getattr(self, "jeux", {})), ensuite)


@methode
def debut_partie(self, jeu):
    self.partie = {"jeu": jeu, "debut": time.time(), "cpu_max": 0, "gpu_max": 0}
    sauf = [m.lower() for m in REGLAGES.get("mini_sauf", []) if m.strip()]
    if REGLAGES.get("mini_en_jeu", True) and not self.mini and not any(m in jeu.lower() for m in sauf):
        self.ouvrir_mini(retenir=False)   # s'ouvre pour la partie, se range à la fin
    profil = REGLAGES.get("profil_en_jeu", "Jeu")
    if REGLAGES.get("auto_profil") and profil in REGLAGES.get("profils", {}) and REGLAGES.get("profil_actif") != profil:
        self.profil_avant_jeu = REGLAGES.get("profil_actif")
        self.activer_profil(profil, ouvrir=False)
        self.notifier(f"{jeu} détecté : profil {profil} activé", "Je remettrai le profil d'avant à la fin de la partie.", "info",
                      cle="auto profil", silence=60)


@methode
def noter_partie(self, cpu, gpu):
    """Appelée à chaque relevé : retient les températures max de la partie en cours."""
    partie = getattr(self, "partie", None)
    if partie:
        partie["cpu_max"] = max(partie["cpu_max"], cpu or 0)
        partie["gpu_max"] = max(partie["gpu_max"], gpu or 0)


@methode
def fin_partie(self):
    partie, self.partie = self.partie, None
    if self.mini and getattr(self, "mini_auto", False):
        self.fermer_mini(retenir=False)
    elif self.mini:
        self.maj_mini()   # cache le compteur de partie
    avant = getattr(self, "profil_avant_jeu", None)
    if REGLAGES.get("auto_profil") and avant and avant in REGLAGES.get("profils", {}):
        self.activer_profil(avant, ouvrir=False)
    self.profil_avant_jeu = None
    if not partie:
        return
    duree = time.time() - partie["debut"]
    if duree < 120:   # moins de 2 minutes : ce n'était pas vraiment une partie
        return
    self.sessions.append({"jeu": partie["jeu"], "debut": partie["debut"], "duree": duree,
                          "cpu_max": partie["cpu_max"], "gpu_max": partie["gpu_max"]})
    self.sessions = self.sessions[-200:]
    ecrire_json(FICHIER_SESSIONS, self.sessions)
    self.afficher_sessions()
    self.remplir_liste_jeux()
    temps = " · ".join(f"{nom} max {v:.0f} °C" for nom, v in (("processeur", partie["cpu_max"]), ("carte graphique", partie["gpu_max"])) if v)
    self.notifier(f"Partie terminée : {partie['jeu']}", f"{duree_lisible(duree)} de jeu" + (f" · {temps}" if temps else ""),
                  "info", lambda: self.aller_a("Jeux", "Sessions"), cle=f"partie {partie['debut']}")


@methode
def afficher_sessions(self):
    self.liste_sessions.delete(*self.liste_sessions.get_children())
    for s in reversed(self.sessions[-60:]):
        self.liste_sessions.insert("", "end", values=(
            s.get("jeu", "?"), quand_lisible(s.get("debut", 0)), duree_lisible(s.get("duree", 0)),
            f"{s['cpu_max']:.0f} °C" if s.get("cpu_max") else "-", f"{s['gpu_max']:.0f} °C" if s.get("gpu_max") else "-"))
    if self.sessions:
        total = sum(s.get("duree", 0) for s in self.sessions)
        self.info_sessions.config(text=pluriel(f"{len(self.sessions)} partie(s) enregistrée(s), {duree_lisible(total)} au total.", len(self.sessions)))
    else:
        self.info_sessions.config(text="Aucune partie enregistrée pour l'instant. Lance un jeu : le résumé arrivera ici à la fin.")


@methode
def afficher_temps(self):
    if self.jeu_actuel:
        self.info_jeu_actuel.config(text=f"En ce moment : {self.jeu_actuel} "
                                         f"(depuis {duree_lisible(time.time() - self.debut_jeu)})", fg=VERT)
    else:
        self.info_jeu_actuel.config(text="Aucun jeu lancé", fg=GRIS)

    # Les 7 derniers jours, du plus ancien au plus récent
    jours = [time.strftime("%Y-%m-%d", time.localtime(time.time() - i * 86400)) for i in range(6, -1, -1)]
    par_jeu, par_jour = {}, []
    for jour in jours:
        total = 0
        for jeu, sec in self.temps.get(jour, {}).items():
            par_jeu[jeu] = par_jeu.get(jeu, 0) + sec
            total += sec
        par_jour.append(total)
    self.info_totaux.config(text=f"Aujourd'hui : {duree_lisible(par_jour[-1])}   ·   "
                                 f"7 derniers jours : {duree_lisible(sum(par_jour))}")
    # Et sur l'accueil
    if self.jeu_actuel:
        self.dash_jeu.config(text=f"{self.jeu_actuel} · {duree_lisible(time.time() - self.debut_jeu)}"[:26], fg=CYAN)
    else:
        self.dash_jeu.config(text="Aucune partie en cours", fg=GRIS)
    self.dash_semaine.config(text=f"7 derniers jours : {duree_lisible(sum(par_jour))}")
    self.dash_top.config(text=f"Le plus joué : {max(par_jeu, key=par_jeu.get)}" if par_jeu else "")

    # Graphique 1 : une barre horizontale par jeu (les 5 plus joués)
    c = self.graph_jeux
    c.delete("all")
    larg = max(c.winfo_width(), 300)
    classement = sorted(par_jeu.items(), key=lambda j: j[1], reverse=True)[:5]
    if not classement:
        c.create_text(larg / 2, 85, text="Pas encore de partie enregistrée cette semaine", fill=GRIS, font=police(10))
    plus_long = max([sec for _, sec in classement], default=1)
    for i, (jeu, sec) in enumerate(classement):
        y = 12 + i * 31
        c.create_text(4, y + 9, text=jeu[:24], fill=TEXTE, anchor="w", font=police(10))
        fin = 200 + (larg - 300) * sec / plus_long
        c.create_line(200, y + 9, larg - 100, y + 9, fill=PISTE, width=6, capstyle="round")
        c.create_line(200, y + 9, max(fin, 201), y + 9, fill=ACCENT if i == 0 else NEUTRE, width=6, capstyle="round")   # le plus joué en couleur
        c.create_text(larg - 84, y + 9, text=duree_lisible(sec), fill=GRIS, anchor="w", font=police(9))

    # Graphique 2 : une colonne par jour
    c = self.graph_jours
    c.delete("all")
    larg = max(c.winfo_width(), 300)
    plus_long = max(par_jour + [3600])
    pas = (larg - 20) / 7
    noms_jours = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]
    for i, (jour, sec) in enumerate(zip(jours, par_jour)):
        x = 10 + i * pas
        haut = (130 - 46) * sec / plus_long
        c.create_rectangle(x + pas * 0.25, 106 - max(haut, 2), x + pas * 0.75, 106, fill=NEUTRE if i < 6 else ACCENT, width=0)   # aujourd'hui en couleur
        c.create_text(x + pas / 2, 119, text=noms_jours[time.strptime(jour, "%Y-%m-%d").tm_wday], fill=ETEINT, font=police(9))
        if sec >= 60:
            c.create_text(x + pas / 2, 97 - haut, text=duree_lisible(sec), fill=TEXTE, font=police(8))


# =============================================================
#  📶 PING  -  dans la mini-fenêtre : le lag vient-il de la box ou de la ligne ?
# =============================================================

import socket

PING_PIC = 100            # ms : au-dessus, c'est un pic de lag
FICHIER_LAG = DOSSIER_APPLI / "lag.txt"


def adresse_box(defaut="192.168.1.1"):
    """L'adresse de la box (passerelle par défaut), demandée à Windows ; sinon celle des box SFR."""
    try:
        sortie = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-NetRoute -DestinationPrefix 0.0.0.0/0 | Sort-Object RouteMetric | Select-Object -First 1).NextHop"],
            capture_output=True, text=True, timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
        socket.inet_aton(sortie)
        return sortie
    except (OSError, subprocess.SubprocessError, ValueError):
        return defaut


def mesurer_ping(hote, port, delai=1.0):
    """Temps (ms) pour ouvrir une connexion, ou None sans réponse. Pas besoin d'être admin."""
    debut = time.perf_counter()
    try:
        with socket.create_connection((hote, port), timeout=delai):
            pass
    except OSError:
        return None
    return (time.perf_counter() - debut) * 1000


def etat_ping(pings, fenetre=10):
    """Ce qu'affiche la mini-fenêtre : (valeur, nom du bloc, couleur de la valeur, couleur du nom).
    On ne parle de lag que si le ping Internet est mauvais au moins 2 fois sur les 10 dernières secondes :
    un pic isolé, ou la box qui tarde à répondre alors qu'Internet va bien, ce n'est pas du lag."""
    if not pings or not pings["Internet"]:
        return "--", "PING", GRIS, GRIS
    net, box = list(pings["Internet"])[-fenetre:], list(pings["Box"])[-fenetre:]
    actuel = net[-1]
    valeur = "×" if actuel is None else f"{actuel:.0f}ms"
    couleur = ROUGE if actuel is None or actuel > PING_PIC else (ORANGE if actuel > 60 else VERT)

    def mauvais(valeurs):
        return sum(1 for v in valeurs if v is None or v > PING_PIC)
    if mauvais(net) < 2:
        return valeur, "PING", couleur, GRIS
    box_muette = all(v is None for v in box)     # box qui ne répond jamais sur ce port : on ne peut pas l'accuser
    if box and not box_muette and mauvais(box) >= 2:
        return valeur, "LAG BOX", couleur, ROUGE
    return valeur, "LAG LIGNE", couleur, ROUGE


@methode
def ping_pour_api(self):
    """Pour la touche Stream Deck « Ping » : relance les mesures, et renvoie le dernier ping et d'où vient le lag."""
    self.ping_demande = time.time()
    self.demarrer_ping()
    pings = getattr(self, "pings", None)
    valeur, nom, _, _ = etat_ping(pings)
    dernier = pings["Internet"][-1] if pings and pings["Internet"] else None
    return {"ms": None if dernier is None else round(dernier), "etat": nom,
            "mesure": bool(pings and pings["Internet"]), "pic": PING_PIC}


@methode
def demarrer_ping(self):
    """Un fil en arrière-plan mesure chaque seconde, seulement quand la mini-fenêtre est affichée
    ou qu'une touche Stream Deck « Ping » le demande."""
    if getattr(self, "pings", None) is not None:
        return
    self.pings = {"Box": deque(maxlen=60), "Internet": deque(maxlen=60)}

    def noter_pic(nom, v):
        try:
            if FICHIER_LAG.exists() and FICHIER_LAG.stat().st_size > 500_000:
                FICHIER_LAG.replace(FICHIER_LAG.with_name("lag.ancien.txt"))
            with open(FICHIER_LAG, "a", encoding="utf-8") as f:
                quoi = "pas de réponse" if v is None else f"{v:.0f} ms"
                jeu = getattr(self, "jeu_actuel", None)
                f.write(time.strftime("%d/%m %H:%M:%S") + f"  {nom} : {quoi}" + (f"  ({jeu})" if jeu else "") + "\n")
        except OSError:
            pass

    def boucle():
        cibles = (("Box", adresse_box(), 80), ("Internet", "1.1.1.1", 443))
        while True:
            pour_la_mini = self.mini and REGLAGES.get("ping_mini", True)
            pour_le_stream_deck = time.time() - getattr(self, "ping_demande", 0) < 10
            if not pour_la_mini and not pour_le_stream_deck:
                for d in self.pings.values():
                    d.clear()
                time.sleep(2)
                continue
            debut = time.time()
            for nom, hote, port in cibles:
                v = mesurer_ping(hote, port)
                self.pings[nom].append(v)
                if v is None or v > PING_PIC:
                    noter_pic(nom, v)
            time.sleep(max(0.2, 1 - (time.time() - debut)))
    threading.Thread(target=boucle, daemon=True).start()


# =============================================================
#  🎬 BEST-OF  -  les dernières secondes de tes clips Medal, bout à bout
# =============================================================

BESTOF_SECONDES = 10      # Medal enregistre ce qui vient de se passer : le meilleur est à la fin
FICHIER_ECARTES = DOSSIER_APPLI / "bestof_ecartes.json"
SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def trouver_ffmpeg():
    """ffmpeg fait le travail vidéo. S'il manque, on l'installe une fois avec pip (imageio-ffmpeg, ~30 Mo)."""
    try:
        import imageio_ffmpeg
    except ImportError:
        if not installer_paquets("imageio-ffmpeg"):
            raise RuntimeError("Installation de ffmpeg ratée. Dans PowerShell : python -m pip install imageio-ffmpeg")
        import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def infos_clip(ffmpeg, clip):
    """Durée (en secondes) et présence de son, lues dans ce qu'ffmpeg raconte sur le fichier."""
    sortie = subprocess.run([ffmpeg, "-hide_banner", "-i", str(clip)], capture_output=True, text=True,
                            errors="replace", creationflags=SANS_FENETRE).stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", sortie).groups()
    return int(h) * 3600 + int(m) * 60 + float(s), "Audio:" in sortie


def lister_clips(dossier, jours):
    limite = time.time() - jours * 86400
    clips = []
    for p in Path(dossier).rglob("*.mp4"):
        try:
            if "BestOf" not in p.parts and p.stat().st_mtime >= limite:
                clips.append(p)
        except OSError:
            pass
    return sorted(clips, key=lambda p: p.stat().st_mtime)


def miniature_clip(ffmpeg, clip, sortie):
    """Une petite image prise 3 secondes avant la fin (le moment qui ira dans le best-of). Renvoie la durée."""
    duree, _ = infos_clip(ffmpeg, clip)
    subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, duree - 3):.2f}",
                    "-i", str(clip), "-frames:v", "1", "-vf", "scale=144:-2", str(sortie)],
                   check=True, creationflags=SANS_FENETRE)
    return duree


def preparer_morceau(ffmpeg, clip, sortie, vertical):
    """Coupe la fin du clip et le met au format commun (taille, images/s, son)."""
    duree, a_du_son = infos_clip(ffmpeg, clip)
    debut, longueur = max(0.0, duree - BESTOF_SECONDES), min(BESTOF_SECONDES, duree)
    if vertical:   # 1080x1920 : le clip au milieu, une version floue derrière pour remplir
        image = ("[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20[fond];"
                 "[b]scale=1080:-2[devant];[fond][devant]overlay=(W-w)/2:(H-h)/2,fps=30,format=yuv420p,setsar=1[v]")
    else:
        image = ("[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
                 "fps=30,format=yuv420p,setsar=1[v]")
    son = ("[0:a]aresample=48000,aformat=channel_layouts=stereo[s0];[1:a][s0]amix=inputs=2:duration=first:normalize=0[s]"
           if a_du_son else "[1:a]anull[s]")   # un silence de base pour que tous les morceaux aient du son
    subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{debut:.2f}", "-t", f"{longueur:.2f}", "-i", str(clip),
                    "-f", "lavfi", "-t", f"{longueur:.2f}", "-i", "anullsrc=r=48000:cl=stereo",
                    "-filter_complex", image + ";" + son, "-map", "[v]", "-map", "[s]",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
                    str(sortie)], check=True, creationflags=SANS_FENETRE)


def fabriquer_best_of(ffmpeg, clips, dossier, vertical, avancer):
    """Assemble les clips choisis. Renvoie (fichier final, nombre de clips utilisés)."""
    import tempfile
    rangement = Path(dossier) / "BestOf"
    rangement.mkdir(parents=True, exist_ok=True)
    nom = f"best-of-{time.strftime('%Y-%m-%d')}{'-vertical' if vertical else ''}"
    final = rangement / f"{nom}.mp4"
    if final.exists():
        final = rangement / f"{nom}-{time.strftime('%Hh%M')}.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        morceaux = []
        for i, clip in enumerate(clips, 1):
            avancer(f"Clip {i} sur {len(clips)} : {clip.name}")
            morceau = Path(tmp) / f"{i:04d}.mp4"
            try:
                preparer_morceau(ffmpeg, clip, morceau, vertical)
                morceaux.append(morceau)
            except (subprocess.CalledProcessError, AttributeError, OSError):
                pass   # clip abîmé ou illisible : on le saute
        if not morceaux:
            raise RuntimeError("Aucun clip n'a pu être lu")
        liste = Path(tmp) / "liste.txt"
        liste.write_text("".join(f"file '{m.as_posix()}'\n" for m in morceaux), encoding="utf-8")
        avancer("Assemblage final…")
        subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
                        "-i", str(liste), "-c", "copy", "-movflags", "+faststart", str(final)],
                       check=True, creationflags=SANS_FENETRE)
    return final, len(morceaux)


@methode
def onglet_best_of(self, page):
    self.bestof_lignes, self.bestof_images, self.bestof_charge = [], [], False
    self.bestof_file = queue.Queue()   # ce que les travaux de fond demandent d'afficher
    libelle(page, "Best-of de tes clips Medal", 13, TEXTE, True).pack(fill="x")
    libelle(page, f"Les {BESTOF_SECONDES} dernières secondes de chaque clip coché, mises bout à bout. Décoche les clips pris sans "
                  "faire exprès : ils resteront décochés la prochaine fois. Tes clips ne sont jamais modifiés.",
            9, GRIS, largeur=860).pack(fill="x", pady=(2, 10))
    options = tk.Frame(page, bg=CARTE)
    options.pack(fill="x")
    libelle(options, "Clips des", 10, GRIS).pack(side="left")
    self.bestof_jours = ttk.Combobox(options, values=["1", "3", "7", "14", "30"], width=4, state="readonly")
    self.bestof_jours.set("7")
    self.bestof_jours.pack(side="left", padx=6)
    self.bestof_jours.bind("<<ComboboxSelected>>", lambda e: self.charger_clips())
    libelle(options, "derniers jours", 10, GRIS).pack(side="left")
    self.bestof_vertical = Interrupteur(options, False)
    self.bestof_vertical.pack(side="left", padx=(24, 6))
    libelle(options, "Format vertical (TikTok, Shorts)", 10, TEXTE).pack(side="left")
    Bouton(options, "🔄 Actualiser", self.charger_clips, petit=True).pack(side="right")

    cadre = tk.Frame(page, bg=FOND, highlightthickness=1, highlightbackground=BORD)
    cadre.pack(fill="both", expand=True, pady=10)
    self.bestof_toile = tk.Canvas(cadre, bg=FOND, highlightthickness=0, height=300)
    defile = ttk.Scrollbar(cadre, orient="vertical", command=self.bestof_toile.yview)
    self.bestof_toile.configure(yscrollcommand=defile.set)
    defile.pack(side="right", fill="y")
    self.bestof_toile.pack(side="left", fill="both", expand=True)
    self.bestof_liste = tk.Frame(self.bestof_toile, bg=FOND)
    fenetre_liste = self.bestof_toile.create_window(0, 0, window=self.bestof_liste, anchor="nw")
    self.bestof_toile.bind("<Configure>", lambda e: self.bestof_toile.itemconfigure(fenetre_liste, width=e.width), add="+")
    self.bestof_liste.bind("<Configure>", lambda e: self.bestof_toile.configure(scrollregion=self.bestof_toile.bbox("all")))
    self.bestof_toile.bind("<Enter>", lambda e: self.bestof_toile.bind_all(
        "<MouseWheel>", lambda ev: self.bestof_toile.yview_scroll(-ev.delta // 120, "units")))
    self.bestof_toile.bind("<Leave>", lambda e: self.bestof_toile.unbind_all("<MouseWheel>"))

    bas = tk.Frame(page, bg=CARTE)
    bas.pack(fill="x")
    self.btn_bestof = Bouton(bas, "🚀 Créer le best-of", self.creer_best_of, "principal")
    self.btn_bestof.pack(side="left")
    Bouton(bas, "📂 Ouvrir le dossier", self.ouvrir_dossier_bestof).pack(side="left", padx=8)
    Bouton(bas, "📱 Sur le téléphone", self.bestof_au_telephone).pack(side="left")
    self.bestof_compte = libelle(bas, "", 10, GRIS)
    self.bestof_compte.pack(side="left", padx=8)
    self.bestof_info = libelle(page, "", 10, GRIS, largeur=860)
    self.bestof_info.pack(fill="x", pady=(8, 0))
    self.relever_best_of()


@methode
def relever_best_of(self):
    """Exécute dans la fenêtre ce que les travaux de fond ont posté (miniatures, avancement)."""
    try:
        while True:
            self.bestof_file.get_nowait()()
    except queue.Empty:
        pass
    except Exception as e:
        journal(f"best-of : {e!r}")
    self.racine.after(200, self.relever_best_of)


@methode
def compter_clips(self):
    coches = sum(v.get() for _, v, _ in self.bestof_lignes)
    self.bestof_compte.config(text=f"{coches} clip{'s' if coches > 1 else ''} coché{'s' if coches > 1 else ''} "
                                   f"sur {len(self.bestof_lignes)}" if self.bestof_lignes else "")
    self.btn_bestof.activer(coches > 0)


@methode
def charger_clips(self):
    self.bestof_charge = True
    for w in self.bestof_liste.winfo_children():
        w.destroy()
    self.bestof_lignes, self.bestof_images = [], []
    self.bestof_generation = getattr(self, "bestof_generation", 0) + 1
    generation = self.bestof_generation
    self.compter_clips()
    self.bestof_info.config(text=f"Je cherche tes clips dans {DOSSIER_MEDAL}…", fg=GRIS)
    jours = int(self.bestof_jours.get())

    def ensuite(clips):
        if generation != self.bestof_generation:
            return
        if isinstance(clips, Exception) or not clips:
            self.bestof_info.config(text=f"Aucun clip de moins de {jours} jours dans {DOSSIER_MEDAL}. "
                                         "Le dossier se change dans Réglages > Général.", fg=GRIS)
            return
        ecartes = set(charger_json(FICHIER_ECARTES, []))
        jours_fr = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
        cases = []
        for clip in clips:
            garde = tk.BooleanVar(value=clip.name not in ecartes)
            ligne = tk.Frame(self.bestof_liste, bg=FOND, pady=4, padx=8)
            ligne.pack(fill="x")
            image = tk.Label(ligne, text="…", bg=CARTE, fg=GRIS, width=18, height=5)
            t = time.localtime(clip.stat().st_mtime)
            date = jours_fr[t.tm_wday] + time.strftime(" %d/%m %H:%M", t)
            texte = libelle(ligne, f"{clip.parent.name}\n{date}", 10, TEXTE if garde.get() else GRIS, fond=FOND)
            case = tk.Checkbutton(ligne, variable=garde, bg=FOND, activebackground=FOND, selectcolor=TEXTE,
                                  command=lambda tx=texte, v=garde: (tx.config(fg=TEXTE if v.get() else GRIS), self.compter_clips()))
            case.pack(side="left")
            image.pack(side="left", padx=(4, 12))
            texte.pack(side="left", fill="x", expand=True)
            Bouton(ligne, "Voir", lambda c=clip: os.startfile(c), petit=True).pack(side="right", padx=(0, 8))
            self.bestof_lignes.append((clip, garde, texte))
            cases.append((clip, image, texte, date))
        self.compter_clips()
        self.bestof_info.config(text="Décoche les clips ratés, puis clique sur « Créer le best-of ».", fg=GRIS)
        threading.Thread(target=self.faire_miniatures, args=(cases, generation), daemon=True).start()
    self.en_fond(lambda: lister_clips(DOSSIER_MEDAL, jours), ensuite)


@methode
def faire_miniatures(self, cases, generation):
    """En arrière-plan : une image par clip, postée une par une à la fenêtre."""
    import tempfile
    try:
        if not getattr(self, "ffmpeg", None):
            self.bestof_file.put(lambda: self.bestof_info.config(
                text="Première fois : j'installe ffmpeg (environ 30 Mo), ça prend une minute…", fg=GRIS))
            self.ffmpeg = trouver_ffmpeg()
            self.bestof_file.put(lambda: self.bestof_info.config(
                text="Décoche les clips ratés, puis clique sur « Créer le best-of ».", fg=GRIS))
    except Exception as e:
        self.bestof_file.put(lambda e=e: self.bestof_info.config(text=str(e), fg=ROUGE))
        return
    if not hasattr(self, "bestof_tmp"):
        self.bestof_tmp = tempfile.mkdtemp(prefix="bestof_")
    for i, (clip, image, texte, date) in enumerate(cases):
        if generation != self.bestof_generation:
            return
        png = Path(self.bestof_tmp) / f"{generation}_{i}.png"
        try:
            duree = miniature_clip(self.ffmpeg, clip, png)
        except (subprocess.CalledProcessError, AttributeError, OSError):
            continue

        def montrer(png=png, image=image, texte=texte, clip=clip, date=date, duree=duree):
            if generation != self.bestof_generation:
                return
            photo = tk.PhotoImage(file=str(png))
            self.bestof_images.append(photo)
            image.config(image=photo, width=photo.width(), height=photo.height(), text="")
            texte.config(text=f"{clip.parent.name}\n{date} · {duree:.0f} s")
        self.bestof_file.put(montrer)


@methode
def creer_best_of(self):
    choisis = [c for c, v, _ in self.bestof_lignes if v.get()]
    if not choisis:
        return
    ecartes = set(charger_json(FICHIER_ECARTES, []))
    for c, v, _ in self.bestof_lignes:
        (ecartes.discard if v.get() else ecartes.add)(c.name)
    ecrire_json(FICHIER_ECARTES, sorted(ecartes)[-500:])
    self.btn_bestof.activer(False)
    vertical = self.bestof_vertical.get()

    def avancer(texte):
        self.bestof_file.put(lambda: self.bestof_info.config(text=texte, fg=GRIS))

    def travail():
        ffmpeg = getattr(self, "ffmpeg", None) or trouver_ffmpeg()
        self.ffmpeg = ffmpeg
        return fabriquer_best_of(ffmpeg, choisis, DOSSIER_MEDAL, vertical, avancer)

    def ensuite(res):
        try:   # d'abord afficher les messages d'avancement encore en attente, pour qu'ils n'écrasent pas le résultat
            while True:
                self.bestof_file.get_nowait()()
        except queue.Empty:
            pass
        self.compter_clips()
        if isinstance(res, Exception):
            self.bestof_info.config(text=f"Oups : {res}", fg=ROUGE)
            return
        final, nb = res
        self.bestof_dernier = final
        self.bestof_info.config(text=f"✓ Best-of prêt ({nb} clips) : {final}", fg=VERT)
        self.notifier("Best-of prêt", f"{nb} clips assemblés dans {final.name}", "info",
                      self.ouvrir_dossier_bestof, cle=f"best-of {final}")
    self.en_fond(travail, ensuite)


@methode
def ouvrir_dossier_bestof(self):
    dossier = DOSSIER_MEDAL / "BestOf"
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        os.startfile(dossier)
    except (OSError, AttributeError):
        pass


# =============================================================
#  📝 NOTES  -  un carnet par jeu (coordonnées de base, quêtes, ce qu'il reste à farmer...)
# =============================================================

FICHIER_NOTES = DOSSIER_APPLI / "notes_jeux.json"


@methode
def onglet_notes(self, page):
    self.notes = charger_json(FICHIER_NOTES, {})
    if not isinstance(self.notes, dict):
        self.notes = {}
    self.note_ouverte, self.note_attente = None, None
    libelle(page, "Ton carnet par jeu", 13, TEXTE, True).pack(fill="x")
    libelle(page, "Coordonnées de ta base, quêtes en cours, ce qu'il te reste à farmer... Tout est enregistré tout seul. "
                  "En jeu : clic droit sur la mini-fenêtre > « Notes » pour l'ouvrir par-dessus le jeu.",
            9, GRIS, largeur=860).pack(fill="x", pady=(2, 10))
    corps = tk.Frame(page, bg=CARTE)
    corps.pack(fill="both", expand=True)
    self.liste_notes = tk.Listbox(corps, bg=FOND, fg=TEXTE, selectbackground=SURFACE, selectforeground=ACCENT,
                                  highlightthickness=1, highlightbackground=BORD, relief="flat", font=police(10),
                                  activestyle="none", width=30, exportselection=False)
    self.liste_notes.pack(side="left", fill="y", padx=(0, 12))
    self.liste_notes.bind("<<ListboxSelect>>", lambda e: self.choisir_note())
    self.texte_note = tk.Text(corps, bg=FOND, fg=TEXTE, insertbackground=TEXTE, relief="flat", wrap="word", undo=True,
                              font=police(11), padx=12, pady=10, highlightthickness=1, highlightbackground=BORD)
    self.texte_note.pack(side="left", fill="both", expand=True)
    self.texte_note.bind("<KeyRelease>", lambda e: self.prevoir_sauvegarde_notes())
    self.info_note = libelle(page, "", 9, GRIS)
    self.info_note.pack(fill="x", pady=(6, 0))


@methode
def jeux_pour_notes(self):
    """Les jeux à proposer : ceux qui ont déjà une note, puis les jeux Steam et ceux déjà joués."""
    jeux = [j for j, t in self.notes.items() if t.strip()]
    for j in list(getattr(self, "jeux", {})) + [j for parties in self.temps.values() for j in parties]:
        if j not in jeux:
            jeux.append(j)
    return jeux


@methode
def remplir_liste_notes(self):
    if not hasattr(self, "liste_notes"):
        return
    self.sauver_note_ouverte()
    jeux = self.jeux_pour_notes()
    self.liste_notes.delete(0, "end")
    for j in jeux:
        self.liste_notes.insert("end", ("• " if self.notes.get(j, "").strip() else "   ") + j)
    self.liste_notes_jeux = jeux
    voulu = self.note_ouverte or getattr(self, "jeu_actuel", None) or (jeux[0] if jeux else None)
    if voulu in jeux:
        i = jeux.index(voulu)
        self.liste_notes.selection_clear(0, "end")
        self.liste_notes.selection_set(i)
        self.liste_notes.see(i)
        self.choisir_note()


@methode
def choisir_note(self):
    choix = self.liste_notes.curselection()
    if not choix:
        return
    self.sauver_note_ouverte()
    jeu = self.liste_notes_jeux[choix[0]]
    self.note_ouverte = jeu
    self.texte_note.delete("1.0", "end")
    self.texte_note.insert("1.0", self.notes.get(jeu, ""))
    self.texte_note.edit_reset()
    self.info_note.config(text=f"Notes de {jeu}")


@methode
def prevoir_sauvegarde_notes(self):
    if self.note_attente:
        self.racine.after_cancel(self.note_attente)
    self.note_attente = self.racine.after(800, self.sauver_note_ouverte)


@methode
def sauver_note_ouverte(self):
    """Recopie le texte affiché dans le carnet, puis enregistre le fichier."""
    self.note_attente = None
    if getattr(self, "note_ouverte", None) and hasattr(self, "texte_note"):
        texte = self.texte_note.get("1.0", "end-1c")
        if texte != self.notes.get(self.note_ouverte, ""):
            self.notes[self.note_ouverte] = texte
            self.ecrire_notes()


@methode
def ecrire_notes(self):
    ecrire_json(FICHIER_NOTES, {j: t for j, t in self.notes.items() if t.strip()})


@methode
def notes_flottantes(self, jeu=None):
    """Une petite fenêtre de notes par-dessus le jeu, pour le jeu en cours (ou le dernier joué)."""
    jeu = jeu or getattr(self, "jeu_actuel", None) or (self.sessions[-1]["jeu"] if self.sessions else None)
    if not jeu:
        self.toast("Lance un jeu d'abord : les notes s'ouvrent pour le jeu en cours", "alerte")
        return
    ancienne = getattr(self, "fenetre_notes", None)
    if ancienne is not None and ancienne.winfo_exists():
        ancienne.fermer()
    self.sauver_note_ouverte()
    f = tk.Toplevel(self.racine, bg=FOND)
    f.title(f"Notes · {jeu}")
    f.attributes("-topmost", True)
    try:
        f.attributes("-alpha", 0.92)
    except tk.TclError:
        pass
    position = REGLAGES.get("notes_pos")
    f.geometry("360x300" + (f"+{position[0]}+{position[1]}" if isinstance(position, list) and len(position) == 2 else ""))
    libelle(f, jeu, 11, ACCENT, True, fond=FOND).pack(fill="x", padx=12, pady=(10, 4))
    zone = tk.Text(f, bg=CARTE, fg=TEXTE, insertbackground=TEXTE, relief="flat", wrap="word", undo=True,
                   font=police(11), padx=10, pady=8)
    zone.pack(fill="both", expand=True, padx=12, pady=(0, 12))
    zone.insert("1.0", self.notes.get(jeu, ""))
    attente = {}

    def sauver():
        attente.pop("id", None)
        self.notes[jeu] = zone.get("1.0", "end-1c")
        self.ecrire_notes()
        if self.note_ouverte == jeu:   # le carnet de la page Jeux suit
            self.texte_note.delete("1.0", "end")
            self.texte_note.insert("1.0", self.notes[jeu])

    def frappe(_e):
        if "id" in attente:
            f.after_cancel(attente["id"])
        attente["id"] = f.after(800, sauver)

    def fermer():
        if "id" in attente:
            f.after_cancel(attente["id"])
        sauver()
        REGLAGES["notes_pos"] = [f.winfo_x(), f.winfo_y()]
        enregistrer_reglages()
        f.destroy()
        self.remplir_liste_notes()
    f.fermer = fermer
    zone.bind("<KeyRelease>", frappe)
    f.bind("<Escape>", lambda e: fermer())
    f.protocol("WM_DELETE_WINDOW", fermer)
    self.fenetre_notes = f
    zone.focus_set()


@methode
def bestof_au_telephone(self):
    """Envoie le dernier best-of au téléphone (pour TikTok), ou laisse choisir dans le dossier BestOf."""
    dernier = getattr(self, "bestof_dernier", None)
    if dernier and Path(dernier).is_file():
        self.envoyer_au_telephone(dernier)
        return
    choisi = filedialog.askopenfilename(title="Vidéo à envoyer au téléphone", initialdir=str(DOSSIER_MEDAL / "BestOf"),
                                        parent=self.racine)
    if choisi:
        self.envoyer_au_telephone(Path(choisi))


# =============================================================
#  🎛 PROFILS  -  Jeu / Travail / Silence en un clic
# =============================================================

@methode
def page_profils(self, cadre):
    self.cadre_profils = tk.Frame(cadre, bg=FOND)
    self.cadre_profils.pack(fill="x")
    auto = Carte(cadre, padx=18, pady=12)
    auto.pack(fill="x", pady=10)
    ligne = tk.Frame(auto, bg=CARTE)
    ligne.pack(fill="x")
    libelle(ligne, "Changement automatique", 11, TEXTE, True).pack(side="left")
    Bouton(ligne, "Régler  ›", lambda: self.aller_a("Réglages", "Jeux"), petit=True).pack(side="right")
    self.info_auto_profil = libelle(auto, "", 9, GRIS, largeur=820)
    self.info_auto_profil.pack(fill="x", pady=(2, 0))

    edition = Carte(cadre, padx=18, pady=14)
    edition.pack(fill="both", expand=True)
    libelle(edition, "Modifier les profils", 12, TEXTE, True).pack(fill="x")
    libelle(edition, "Sépare les applis par des virgules. « Fermer » : le nom du programme (Steam.exe). « Ouvrir » : un chemin, "
                     "un lien (steam://...) ou simplement Discord. Les profils ne touchent jamais au volume de ton casque.",
            9, GRIS, largeur=820).pack(fill="x", pady=(2, 8))
    grille = tk.Frame(edition, bg=CARTE)
    grille.pack(fill="x")
    self.champs_profils = {}
    grille.columnconfigure(2, weight=2)   # les deux dernières colonnes se partagent la place qui reste
    grille.columnconfigure(3, weight=3)
    for col, titre in enumerate(["", "Alimentation", "Applis à fermer", "Applis à ouvrir"]):
        petit_titre(grille, titre).grid(row=0, column=col, sticky="w", padx=4, pady=(0, 4))
    for rangee, (nom, p) in enumerate(REGLAGES["profils"].items(), start=1):
        libelle(grille, nom, 10, TEXTE, True).grid(row=rangee, column=0, sticky="w", padx=(4, 12), pady=4)
        plan = ttk.Combobox(grille, values=list(NOMS_PLANS.values()), state="readonly", width=20)
        plan.set(NOMS_PLANS.get(p.get("plan"), "Utilisation normale"))
        plan.grid(row=rangee, column=1, padx=4)
        champs = {"plan": plan}
        for col, cle, larg in ((2, "fermer", 18), (3, "ouvrir", 24)):
            c = champ(grille, larg, valeur=", ".join(p.get(cle) or []))
            c.grid(row=rangee, column=col, padx=4, ipady=4, sticky="ew")
            champs[cle] = c
        self.champs_profils[nom] = champs
    Bouton(edition, "💾 Enregistrer les profils", self.sauver_profils, "principal").pack(anchor="w", pady=(12, 0))
    self.dessiner_profils()


@methode
def dessiner_profils(self):
    vider(self.cadre_profils)
    actif = REGLAGES.get("profil_actif")
    dernier = len(REGLAGES["profils"]) - 1
    for col, (nom, p) in enumerate(REGLAGES["profils"].items()):
        self.cadre_profils.columnconfigure(col, weight=1, uniform="p")
        couleur = [CYAN, VIOLET, ROSE][col % 3]
        c = Carte(self.cadre_profils, padx=18, pady=14, bordure=couleur if nom == actif else BORD)
        c.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 4, 0 if col == dernier else 4))
        haut = tk.Frame(c, bg=CARTE)
        haut.pack(fill="x")
        libelle(haut, nom, 16, couleur).pack(side="left")
        if nom == actif:
            tk.Label(haut, text="Actif", bg=CARTE, fg=couleur, font=police(9)).pack(side="right")
        resume = ["Alimentation : " + NOMS_PLANS.get(p.get("plan"), "inchangée")]
        if p.get("fermer"):
            resume.append("Ferme " + ", ".join(a.replace(".exe", "") for a in p["fermer"]))
        if p.get("ouvrir"):
            resume.append("Ouvre " + ", ".join(a.split("://")[0].capitalize() if "://" in a else Path(a).stem for a in p["ouvrir"]))
        libelle(c, "\n".join(resume), 9, GRIS, largeur=240).pack(fill="x", pady=(6, 10))
        Bouton(c, "✓ Activé" if nom == actif else "Activer", lambda n=nom: self.activer_profil(n),
               "discret" if nom == actif else "principal").pack(anchor="w")
    if REGLAGES.get("auto_profil"):
        self.info_auto_profil.config(text=f"Activé : dès qu'un jeu démarre, le profil {REGLAGES.get('profil_en_jeu', 'Jeu')} se met tout seul "
                                          "(sans ouvrir d'appli), et le profil d'avant revient à la fin de la partie.", fg=VERT)
    else:
        self.info_auto_profil.config(text="Désactivé. Tu peux demander à la boîte à outils de passer toute seule au profil Jeu "
                                          "quand un jeu démarre.", fg=GRIS)
    self.maj_actions_rapides()


@methode
def activer_profil(self, nom, ouvrir=True):
    if nom not in REGLAGES.get("profils", {}):
        return

    def ensuite(fait):
        if isinstance(fait, Exception):
            self.toast(f"Profil {nom} : erreur ({fait})", "alerte")
            return
        self.toast(f"Profil {nom} activé" + (" : " + ", ".join(fait) if fait else ""))
        self.dessiner_profils()
    self.en_fond(lambda: appliquer_profil(nom, ouvrir), ensuite)


@methode
def sauver_profils(self):
    plans = {v: k for k, v in NOMS_PLANS.items()}
    for nom, champs in self.champs_profils.items():
        p = REGLAGES["profils"][nom]
        p["plan"] = plans.get(champs["plan"].get(), "SCHEME_BALANCED")
        p["fermer"] = [a.strip() for a in champs["fermer"].get().split(",") if a.strip()]
        p["ouvrir"] = [a.strip() for a in champs["ouvrir"].get().split(",") if a.strip()]
        p["volume"] = None   # les profils ne règlent plus le volume (demande de Crz)
    enregistrer_reglages()
    self.dessiner_profils()
    self.toast("Profils enregistrés")


# =============================================================
#  🧹 ENTRETIEN  -  nettoyer, ranger, démarrage de Windows
# =============================================================

def programmes_demarrage():
    """Ce que Windows lance à l'ouverture de ta session : [(nom, commande, activé ?, où)].
    On LIT seulement le registre et le dossier Démarrage : rien n'est modifié."""
    try:
        import winreg
    except ImportError:
        return []
    base = r"Software\Microsoft\Windows\CurrentVersion"

    def valeurs(racine, chemin):
        trouve = {}
        try:
            with winreg.OpenKey(racine, chemin) as cle:
                i = 0
                while True:
                    try:
                        nom, valeur, _ = winreg.EnumValue(cle, i)
                    except OSError:
                        break
                    trouve[nom] = valeur
                    i += 1
        except OSError:
            pass
        return trouve

    def actif(approuves, nom):   # Windows note ici ce que tu as désactivé (1er octet impair = désactivé)
        v = approuves.get(nom)
        return not (isinstance(v, bytes) and v and v[0] % 2 == 1)

    resultat = []
    for racine, run, approuve, ou in (
            (winreg.HKEY_CURRENT_USER, base + r"\Run", base + r"\Explorer\StartupApproved\Run", "ton compte"),
            (winreg.HKEY_LOCAL_MACHINE, base + r"\Run", base + r"\Explorer\StartupApproved\Run", "tout le PC"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run",
             base + r"\Explorer\StartupApproved\Run32", "tout le PC")):
        approuves = valeurs(racine, approuve)
        for nom, commande in valeurs(racine, run).items():
            resultat.append((nom, str(commande), actif(approuves, nom), ou))
    approuves = valeurs(winreg.HKEY_CURRENT_USER, base + r"\Explorer\StartupApproved\StartupFolder")
    try:
        for f in LANCEUR_DEMARRAGE.parent.iterdir():
            if f.suffix.lower() in (".lnk", ".vbs", ".bat", ".cmd", ".exe", ".url"):
                nom = "Boîte à outils (cette appli)" if f.name == LANCEUR_DEMARRAGE.name else f.stem
                resultat.append((nom, str(f), actif(approuves, f.name), "dossier Démarrage"))
    except OSError:
        pass
    return sorted(resultat, key=lambda r: (not r[2], r[0].lower()))


@methode
def page_entretien(self, cadre):
    onglets = self.sous_pages["Entretien"] = Onglets(cadre)
    onglets.pack(fill="both", expand=True)

    # ----- Nettoyer -----
    nettoyer = onglets.ajouter("Nettoyer")
    libelle(nettoyer, "Faire de la place", 13, TEXTE, True).pack(fill="x")
    libelle(nettoyer, "1. Coche ce que tu veux nettoyer.   2. « Analyser » montre la place que ça libère.   "
                      "3. « Nettoyer » demande confirmation, puis supprime.", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 8))
    self.cadre_zones = tk.Frame(nettoyer, bg=CARTE)
    self.cadre_zones.pack(fill="x", pady=4)
    self.construire_zones()
    boutons = tk.Frame(nettoyer, bg=CARTE)
    boutons.pack(fill="x", pady=(8, 0))
    Bouton(boutons, "🔍 Analyser", self.analyser).pack(side="left", padx=(0, 8))
    self.btn_nettoyer = Bouton(boutons, "🧹 Nettoyer", self.nettoyer, "succes")
    self.btn_nettoyer.pack(side="left")
    self.btn_nettoyer.activer(False)
    self.resultat_nettoyage = libelle(nettoyer, "", 11, VERT, True)
    self.resultat_nettoyage.pack(fill="x", pady=(10, 0))
    self.info_dernier_nettoyage = libelle(nettoyer, "", 9, GRIS)
    self.info_dernier_nettoyage.pack(fill="x")
    self.afficher_dernier_nettoyage()
    tete = tk.Frame(nettoyer, bg=CARTE)
    tete.pack(fill="x", pady=(20, 0))
    libelle(tete, "Pubs de Windows", 13, TEXTE, True).pack(side="left")
    Bouton(tete, "Remettre comme avant", self.remettre_pubs_windows, petit=True).pack(side="right")
    Bouton(tete, "Couper les pubs", self.couper_pubs_windows, "principal", petit=True).pack(side="right", padx=8)
    libelle(nettoyer, "Coupe les suggestions et les pubs du menu Démarrer, de l'écran de verrouillage, des notifications, "
                      "de la recherche, et l'identifiant de publicité. Ce ne sont que des réglages de ton compte Windows : "
                      "rien n'est supprimé, et « Remettre comme avant » remet tes anciens réglages.", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 4))
    self.info_pubs = libelle(nettoyer, "", 10, GRIS)
    self.info_pubs.pack(fill="x")
    self.afficher_pubs_windows()

    # ----- Ranger -----
    ranger_ = onglets.ajouter("Ranger")
    libelle(ranger_, "Ranger un dossier", 13, TEXTE, True).pack(fill="x")
    libelle(ranger_, "Range les fichiers en vrac d'un dossier dans des sous-dossiers par type (Images, Vidéos, Documents...). "
                     "Rien n'est supprimé, et les sous-dossiers existants ne sont pas touchés.", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 8))
    self.info_dossier_rangeur = libelle(ranger_, f"Dossier à ranger : {DOSSIER_A_RANGER}", 10, TEXTE)
    self.info_dossier_rangeur.pack(fill="x")
    lien = tk.Label(ranger_, text="Changer de dossier  ›", bg=CARTE, fg=ACCENT, font=police(9), cursor="hand2", anchor="w")
    lien.pack(fill="x")
    lien.bind("<Button-1>", lambda e: self.aller_a("Réglages", "Général"))
    boutons = tk.Frame(ranger_, bg=CARTE)
    boutons.pack(fill="x", pady=10)
    Bouton(boutons, "🔍 Aperçu", self.voir_apercu).pack(side="left", padx=(0, 8))
    self.btn_ranger = Bouton(boutons, "📂 Ranger", self.lancer_rangement, "succes")
    self.btn_ranger.pack(side="left")
    self.btn_ranger.activer(False)
    self.apercu = libelle(ranger_, "Clique sur Aperçu pour voir ce qui serait rangé (ça ne déplace rien).", 10, GRIS)
    self.apercu.pack(fill="x")
    self.plan = {}
    libelle(ranger_, "Captures d'écran par jeu", 13, TEXTE, True).pack(fill="x", pady=(22, 0))
    libelle(ranger_, "Range tes captures (Win+Impr écran, Game Bar) dans un dossier par jeu, grâce aux parties enregistrées "
                     "dans Jeux > Sessions. Les captures prises hors d'une partie ne bougent pas.", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 8))
    Bouton(ranger_, "📂 Trier mes captures", self.trier_captures).pack(anchor="w")
    self.info_captures = libelle(ranger_, "", 10, GRIS)
    self.info_captures.pack(fill="x", pady=(6, 0))

    # ----- Téléphone -----
    self.onglet_telephone(onglets.ajouter("Téléphone"))

    # ----- Démarrage -----
    demarrage = onglets.ajouter("Démarrage")
    tete = tk.Frame(demarrage, bg=CARTE)
    tete.pack(fill="x")
    libelle(tete, "Ce qui se lance avec Windows", 13, TEXTE, True).pack(side="left")
    Bouton(tete, "🪟 Régler dans Windows", lambda: os.startfile("ms-settings:startupapps"), petit=True).pack(side="right")
    Bouton(tete, "🔄 Actualiser", self.charger_demarrage, petit=True).pack(side="right", padx=8)
    libelle(demarrage, "Plus il y a de programmes au démarrage, plus le PC met de temps à être prêt. Cette liste est en lecture seule : "
                       "pour en désactiver un, utilise le bouton « Régler dans Windows ».", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 8))
    self.liste_demarrage = ttk.Treeview(demarrage, columns=("nom", "etat", "ou"), show="headings", height=13, selectmode="none")
    for col, titre, larg in (("nom", "Programme", 420), ("etat", "État", 130), ("ou", "Pour", 170)):
        self.liste_demarrage.heading(col, text=titre, anchor="w")
        self.liste_demarrage.column(col, width=larg, anchor="w")
    self.liste_demarrage.tag_configure("off", foreground=ETEINT)
    self.liste_demarrage.pack(fill="both", expand=True)
    self.info_demarrage = libelle(demarrage, "", 9, GRIS)
    self.info_demarrage.pack(fill="x", pady=(6, 0))
    onglets.quand_change = lambda nom: nom == "Démarrage" and self.charger_demarrage()


@methode
def afficher_dernier_nettoyage(self):
    dernier = REGLAGES.get("dernier_nettoyage")
    if not dernier:
        self.info_dernier_nettoyage.config(text="Aucun nettoyage fait avec la boîte à outils pour l'instant.")
        return
    try:
        jours = int((time.time() - time.mktime(time.strptime(dernier, "%Y-%m-%d"))) // 86400)
    except ValueError:
        return
    self.info_dernier_nettoyage.config(text="Dernier nettoyage : " + ("aujourd'hui." if jours <= 0 else pluriel(f"il y a {jours} jour(s).", jours)))


@methode
def construire_zones(self):
    """(Re)crée une case à cocher par zone de nettoyage."""
    vider(self.cadre_zones)
    self.zones = zones_nettoyage()
    self.clips = []
    for zone in self.zones:
        ligne = tk.Frame(self.cadre_zones, bg=CARTE)
        ligne.pack(fill="x", pady=2)
        zone["var"] = tk.BooleanVar(value=zone["coche"])
        tk.Checkbutton(ligne, text=zone["nom"], variable=zone["var"], bg=CARTE, fg=TEXTE, selectcolor=CHAMP,
                       activebackground=CARTE, activeforeground=TEXTE, font=police(10), anchor="w",
                       highlightthickness=0, bd=0).pack(side="left")
        zone["taille_lbl"] = tk.Label(ligne, text="", bg=CARTE, fg=ACCENT, font=police(10, True))
        zone["taille_lbl"].pack(side="right")
        zone["taille"] = 0


@methode
def analyser(self):
    self.resultat_nettoyage.config(text="Analyse en cours...", fg=GRIS)

    def travail():
        tailles = {}
        for zone in self.zones:
            if zone["cle"] == "medal":
                clips = vieux_clips()
                tailles["medal"] = (sum(c.stat().st_size for c in clips), clips)
            else:
                tailles[zone["cle"]] = (sum(taille_dossier(d) for d in zone["dossiers"] if d.exists()), None)
        return tailles

    def ensuite(tailles):
        if isinstance(tailles, Exception):
            self.resultat_nettoyage.config(text=f"Erreur : {tailles}", fg=ROUGE)
            return
        for zone in self.zones:
            zone["taille"], clips = tailles[zone["cle"]]
            texte = taille_lisible(zone["taille"])
            if zone["cle"] == "medal":
                self.clips = clips
                texte = f"{len(clips)} clips · {texte}" if DOSSIER_MEDAL.exists() else "dossier introuvable"
            zone["taille_lbl"].config(text=texte)
        total = sum(z["taille"] for z in self.zones if z["var"].get())
        self.resultat_nettoyage.config(text=f"Les cases cochées libéreraient environ {taille_lisible(total)}.", fg=TEXTE)
        self.btn_nettoyer.activer(True)
    self.en_fond(travail, ensuite)


@methode
def nettoyer(self):
    choisies = [z for z in self.zones if z["var"].get()]
    if not choisies:
        self.resultat_nettoyage.config(text="Coche au moins une case", fg=ORANGE)
        return
    liste = "\n".join(f"• {z['nom'].split(' (')[0]} : {taille_lisible(z['taille'])}" for z in choisies)
    if not messagebox.askyesno("Nettoyer", f"Je nettoie :\n\n{liste}\n\nOn y va ?"):
        return
    self.resultat_nettoyage.config(text="Nettoyage en cours...", fg=GRIS)

    def travail():
        libere = 0
        for zone in choisies:
            if zone["cle"] == "medal":
                libere += supprimer(self.clips)
            elif zone["cle"] == "maj":
                if nettoyer_maj_windows():
                    libere += zone["taille"]
            else:
                avant = sum(taille_dossier(d) for d in zone["dossiers"])
                for d in zone["dossiers"]:
                    vider_dossier(d)
                libere += avant - sum(taille_dossier(d) for d in zone["dossiers"])
        return libere

    def ensuite(libere):
        if isinstance(libere, Exception):
            self.resultat_nettoyage.config(text=f"Erreur : {libere}", fg=ROUGE)
            return
        self.noter("nettoye", libere, "somme")
        REGLAGES["dernier_nettoyage"] = time.strftime("%Y-%m-%d")
        enregistrer_reglages()
        self.afficher_dernier_nettoyage()
        self.analyser()
        self.racine.after(1500, lambda: self.resultat_nettoyage.config(text=f"✓ {taille_lisible(libere)} libérés", fg=VERT))
        self.toast(f"{taille_lisible(libere)} libérés")
    self.en_fond(travail, ensuite)


@methode
def voir_apercu(self):
    self.plan = plan_rangement()
    if not DOSSIER_A_RANGER.exists():
        self.apercu.config(text=f"Le dossier {DOSSIER_A_RANGER} n'existe pas. Change-le dans les Réglages.", fg=ORANGE)
        self.btn_ranger.activer(False)
    elif not self.plan:
        self.apercu.config(text="Rien à ranger, c'est déjà propre", fg=VERT)
        self.btn_ranger.activer(False)
    else:
        lignes = [pluriel(f"{cat} : {len(liste)} fichier(s)", len(liste)) for cat, liste in sorted(self.plan.items())]
        self.apercu.config(text="Voilà ce qui serait rangé :\n\n" + "\n".join(lignes), fg=TEXTE)
        self.btn_ranger.activer(True)


@methode
def lancer_rangement(self):
    total = sum(len(l) for l in self.plan.values())
    if total and messagebox.askyesno("Ranger", f"Ranger ces {total} fichiers dans des sous-dossiers de\n{DOSSIER_A_RANGER} ?"):
        n = ranger(self.plan)
        self.apercu.config(text=pluriel(f"✓ {n} fichier(s) rangé(s)", n), fg=VERT)
        self.btn_ranger.activer(False)


DOSSIERS_CAPTURES = [Path.home() / "Pictures" / "Screenshots", Path.home() / "Pictures" / "Captures d’écran",
                     Path.home() / "Videos" / "Captures"]
EXTENSIONS_CAPTURES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".mp4")


def nom_de_dossier(texte):
    """« ARK: Survival Evolved » -> « ARK Survival Evolved » (Windows refuse certains caractères)."""
    return " ".join("".join(" " if c in '<>:"/\\|?*' else c for c in texte).split()).strip(" .") or "Jeu"


def plan_captures(sessions, dossiers=None, marge=60):
    """{dossier du jeu: [captures]} : une capture va au jeu dont la partie était en cours quand elle a été prise."""
    parties = [(s["debut"] - marge, s["debut"] + s.get("duree", 0) + marge, s["jeu"]) for s in sessions if s.get("jeu")]
    plan = {}
    for dossier in dossiers or DOSSIERS_CAPTURES:
        if not dossier.exists():
            continue
        for f in dossier.iterdir():
            try:
                if not (f.is_file() and f.suffix.lower() in EXTENSIONS_CAPTURES):
                    continue
                quand = f.stat().st_mtime
            except OSError:
                continue
            for debut, fin, jeu in parties:
                if debut <= quand <= fin:
                    plan.setdefault(dossier / nom_de_dossier(jeu), []).append(f)
                    break
    return plan


def ranger_captures(plan):
    deplaces = 0
    for dossier, liste in plan.items():
        dossier.mkdir(exist_ok=True)
        for f in liste:
            cible, n = dossier / f.name, 1
            while cible.exists():
                cible = dossier / f"{f.stem} ({n}){f.suffix}"
                n += 1
            try:
                shutil.move(str(f), str(cible))
                deplaces += 1
            except OSError:
                pass
    return deplaces


@methode
def trier_captures(self):
    plan = plan_captures(self.sessions)
    total = sum(len(l) for l in plan.values())
    if not total:
        self.info_captures.config(text="Aucune capture prise pendant une partie enregistrée. Rien à trier.", fg=GRIS)
        return
    lignes = [pluriel(f"{d.name} : {len(l)} capture(s)", len(l)) for d, l in sorted(plan.items(), key=lambda x: -len(x[1]))]
    if messagebox.askyesno("Captures d'écran", "Ranger ces captures dans un dossier par jeu ?\n\n" + "\n".join(lignes)):
        n = ranger_captures(plan)
        self.info_captures.config(text=pluriel(f"✓ {n} capture(s) rangée(s) par jeu", n), fg=VERT)


@methode
def charger_demarrage(self):
    def ensuite(programmes):
        if isinstance(programmes, Exception):
            programmes = []
        self.liste_demarrage.delete(*self.liste_demarrage.get_children())
        for nom, commande, actif, ou in programmes:
            self.liste_demarrage.insert("", "end", values=(nom, "Activé" if actif else "Désactivé", ou), tags=() if actif else ("off",))
        actifs = sum(1 for p in programmes if p[2])
        if programmes:
            self.info_demarrage.config(text=pluriel(f"{actifs} programme(s) activé(s)", actifs) + f" au démarrage sur {len(programmes)}. "
                                            "Certaines applis (Discord, Steam...) ont aussi leur propre réglage « lancer au démarrage ».")
        else:
            self.info_demarrage.config(text="Aucun programme trouvé (ou lecture impossible).")
    self.en_fond(programmes_demarrage, ensuite)


# =============================================================
#  📊 RAPPORT DE LA SEMAINE
# =============================================================

@methode
def preparer_stats(self):
    self.stats = charger_json(FICHIER_STATS, {})
    self.stats_a_sauver = False
    self.racine.after(60 * 1000, self.sauver_stats)


@methode
def noter(self, cle, valeur, mode="max"):
    """Ajoute une statistique du jour (mode "max" = on garde la plus grande, "somme" = on additionne)."""
    if valeur is None:
        return
    jour = self.stats.setdefault(time.strftime("%Y-%m-%d"), {})
    jour[cle] = max(jour.get(cle, 0), valeur) if mode == "max" else jour.get(cle, 0) + valeur
    self.stats_a_sauver = True


@methode
def sauver_stats(self):
    if self.stats_a_sauver:
        ecrire_json(FICHIER_STATS, self.stats)
        self.stats_a_sauver = False
    try:   # garde-fou : si plantage.txt enfle (plus de 2 Mo), on arrête d'y écrire
        if _FICHIER_PLANTAGE and (DOSSIER_APPLI / "plantage.txt").stat().st_size > 2_000_000:
            import faulthandler
            faulthandler.disable()
    except OSError:
        pass
    self.racine.after(60 * 1000, self.sauver_stats)


@methode
def page_rapport(self, cadre):
    haut = tk.Frame(cadre, bg=CARTE)
    haut.pack(fill="x")
    self.titre_rapport = libelle(haut, "", 13, TEXTE, True)
    self.titre_rapport.pack(side="left")
    self.choix_semaine = -1
    self.boutons_semaine = {}
    for valeur, nom in ((0, "Cette semaine"), (-1, "Semaine dernière")):
        b = tk.Label(haut, text=nom, bg=CARTE, fg=GRIS, font=police(9), padx=10, pady=4, cursor="hand2")
        b.pack(side="right", padx=(6, 0))
        b.bind("<Button-1>", lambda e, v=valeur: self.choisir_semaine(v))
        self.boutons_semaine[valeur] = b
    self.cadre_rapport = tk.Frame(cadre, bg=CARTE)
    self.cadre_rapport.pack(fill="both", expand=True, pady=(10, 0))
    self.choisir_semaine(-1 if any(bilan_semaine(self.stats, charger_temps(), -1).values()) else 0)
    # Le lundi (ou au 1er lancement de la semaine), on te le signale
    semaine = time.strftime("%G-%V")
    if REGLAGES.get("dernier_rapport") != semaine:
        REGLAGES["dernier_rapport"] = semaine
        enregistrer_reglages()
        b = bilan_semaine(self.stats, charger_temps(), -1)
        if b["jeu_total"] or b["cpu_max"] or b["gpu_max"]:
            self.racine.after(6000, lambda: self.notifier("Ton rapport de la semaine est prêt",
                                                          f"{duree_lisible(b['jeu_total'])} de jeu la semaine dernière.", "info",
                                                          lambda: self.aller_a("Rapport"), cle="rapport " + semaine))


@methode
def choisir_semaine(self, decalage):
    self.choix_semaine = decalage
    for v, b in self.boutons_semaine.items():
        b.config(bg=SURFACE if v == decalage else CARTE, fg=TEXTE if v == decalage else GRIS)
    self.afficher_rapport()


@methode
def afficher_rapport(self):
    vider(self.cadre_rapport)
    decalage = self.choix_semaine
    temps = charger_temps()
    b = bilan_semaine(self.stats, temps, decalage)
    avant = bilan_semaine(self.stats, temps, decalage - 1)
    debut = time.strftime("%d/%m", time.strptime(b["jours"][0], "%Y-%m-%d"))
    fin = time.strftime("%d/%m", time.strptime(b["jours"][-1], "%Y-%m-%d"))
    self.titre_rapport.config(text=f"Semaine du {debut} au {fin}")

    grille = tk.Frame(self.cadre_rapport, bg=CARTE)
    grille.pack(fill="x")
    ecart = b["jeu_total"] - avant["jeu_total"]
    tendance = (f"{'+' if ecart >= 0 else '−'}{duree_lisible(abs(ecart))} vs semaine d'avant" if avant["jeu_total"] else "")
    cases = [
        ("Temps de jeu", duree_lisible(b["jeu_total"]), tendance, CYAN),
        ("Processeur au plus chaud", f"{b['cpu_max']:.0f}°" if b["cpu_max"] else "--",
         "a dépassé ton alerte" if b["cpu_max"] >= ALERTE_CPU else "rien à signaler", ROUGE if b["cpu_max"] >= ALERTE_CPU else CYAN),
        ("Carte graphique au plus chaud", f"{b['gpu_max']:.0f}°" if b["gpu_max"] else "--",
         "a dépassé ton alerte" if b["gpu_max"] >= ALERTE_GPU else "rien à signaler", ROUGE if b["gpu_max"] >= ALERTE_GPU else ROSE),
        ("Place libérée", taille_lisible(b["nettoye"]), "avec le nettoyeur", VERT),
        ("Mises à jour", str(int(b["maj"])), "applis mises à jour", VIOLET),
    ]
    for col, (titre, valeur, detail, couleur) in enumerate(cases):
        grille.columnconfigure(col, weight=1, uniform="r")
        c = tk.Frame(grille, bg=SURFACE, padx=14, pady=12)
        c.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 4, 4))
        libelle(c, titre, 9, GRIS, fond=SURFACE, largeur=140).pack(fill="x")
        libelle(c, valeur, 20, couleur, fond=SURFACE).pack(fill="x", pady=(4, 0))
        libelle(c, detail, 9, ETEINT, fond=SURFACE, largeur=150).pack(fill="x")

    bas = tk.Frame(self.cadre_rapport, bg=CARTE)
    bas.pack(fill="x", pady=(14, 0))
    bas.columnconfigure(0, weight=1, uniform="b")
    bas.columnconfigure(1, weight=1, uniform="b")
    gauche = tk.Frame(bas, bg=CARTE)
    gauche.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
    petit_titre(gauche, "Tes jeux les plus joués").pack(fill="x", pady=(0, 6))
    if not b["top"]:
        libelle(gauche, "Pas de partie cette semaine-là.", 10, GRIS).pack(fill="x")
    for rang, (jeu, sec) in enumerate(b["top"], start=1):
        ligne = tk.Frame(gauche, bg=CARTE)
        ligne.pack(fill="x", pady=3)
        tk.Label(ligne, text=str(rang), bg=CARTE, fg=ETEINT, font=police(10), width=2, anchor="w").pack(side="left")
        libelle(ligne, jeu, 11, TEXTE).pack(side="left", padx=(4, 10))
        libelle(ligne, duree_lisible(sec), 10, GRIS).pack(side="right")
    semaine = set(b["jours"])
    parties = [s for s in getattr(self, "sessions", []) if time.strftime("%Y-%m-%d", time.localtime(s.get("debut", 0))) in semaine]
    if parties:
        plus_longue = max(parties, key=lambda s: s.get("duree", 0))
        libelle(gauche, f"{len(parties)} partie{'s' if len(parties) > 1 else ''} · la plus longue : {plus_longue['jeu']} ({duree_lisible(plus_longue['duree'])})",
                9, GRIS, largeur=380).pack(fill="x", pady=(8, 0))
    droite = tk.Frame(bas, bg=CARTE)
    droite.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
    petit_titre(droite, "Temps de jeu par jour").pack(fill="x", pady=(0, 6))
    toile = tk.Canvas(droite, bg=CARTE, height=150, highlightthickness=0)
    toile.pack(fill="x")
    par_jour = [sum(temps.get(j, {}).values()) for j in b["jours"]]

    def dessiner(_evt=None):
        toile.delete("all")
        larg, plus_long = max(toile.winfo_width(), 280), max(par_jour + [3600])
        record = max(range(7), key=lambda i: par_jour[i]) if any(par_jour) else -1   # le jour le plus joué ressort
        pas = (larg - 10) / 7
        for i, sec in enumerate(par_jour):
            x, haut = 5 + i * pas, 96 * sec / plus_long
            toile.create_rectangle(x + pas * 0.22, 122 - max(haut, 2), x + pas * 0.78, 122, fill=(ACCENT if i == record else NEUTRE) if sec else PISTE, width=0)
            toile.create_text(x + pas / 2, 136, text=["lun", "mar", "mer", "jeu", "ven", "sam", "dim"][i], fill=ETEINT, font=police(9))
            if sec >= 60:
                toile.create_text(x + pas / 2, 113 - haut, text=duree_lisible(sec), fill=TEXTE, font=police(8))
    toile.bind("<Configure>", dessiner)
    self.carte_heures(self.cadre_rapport)


JOURS_COURTS = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]


def heures_de_jeu(sessions, maintenant=None, semaines=4):
    """Minutes jouées par jour de la semaine (0 = lundi) et par heure, sur les dernières semaines : grille[jour][heure]."""
    maintenant = maintenant or time.time()
    grille = [[0.0] * 24 for _ in range(7)]
    for s in sessions:
        debut, duree = s.get("debut", 0), s.get("duree", 0)
        if not debut or debut < maintenant - semaines * 7 * 86400:
            continue
        t, fin = debut, debut + duree
        while t < fin:   # on découpe la partie heure par heure (une partie de 21 h 40 à 23 h 10 compte sur 3 cases)
            l = time.localtime(t)
            prochaine = t + (60 - l.tm_min) * 60 - l.tm_sec
            grille[l.tm_wday][l.tm_hour] += (min(prochaine, fin) - t) / 60
            t = prochaine
    return grille


def phrase_heures(grille):
    """« Tu joues surtout le samedi, entre 21 h et minuit. » (le créneau de 3 heures le plus joué)"""
    if not any(any(j) for j in grille):
        return "Pas encore assez de parties pour savoir quand tu joues."
    jour, heure = max(((j, h) for j in range(7) for h in range(24)),
                      key=lambda jh: sum(grille[jh[0]][(jh[1] + k) % 24] for k in range(3)))
    noms = ["le lundi", "le mardi", "le mercredi", "le jeudi", "le vendredi", "le samedi", "le dimanche"]
    fin = (heure + 3) % 24
    return f"Tu joues surtout {noms[jour]}, entre {heure} h et {'minuit' if fin == 0 else f'{fin} h'}."


def melanger(c1, c2, part):
    """Couleur entre c1 et c2 (part = 0 : c1, part = 1 : c2)."""
    a, b = [int(c1[i:i + 2], 16) for i in (1, 3, 5)], [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * part):02x}" for x, y in zip(a, b))


@methode
def carte_heures(self, parent):
    """La carte « Quand tu joues » : une case par jour et par heure, plus c'est clair, plus tu as joué."""
    cadre = tk.Frame(parent, bg=CARTE)
    cadre.pack(fill="x", pady=(24, 0))
    grille = heures_de_jeu(getattr(self, "sessions", []))
    tete = tk.Frame(cadre, bg=CARTE)
    tete.pack(fill="x", pady=(0, 6))
    petit_titre(tete, "Quand tu joues (4 dernières semaines)").pack(side="left")
    libelle(tete, phrase_heures(grille), 9, GRIS).pack(side="right")
    toile = tk.Canvas(cadre, bg=CARTE, height=7 * 15 + 18, highlightthickness=0)
    toile.pack(fill="x")
    plus = max(max(j) for j in grille) or 1

    def dessiner(_evt=None):
        toile.delete("all")
        larg = max(toile.winfo_width(), 400)
        pas = (larg - 40) / 24
        for j in range(7):
            toile.create_text(0, j * 15 + 7, text=JOURS_COURTS[j], fill=ETEINT, font=police(8), anchor="w")
            for h in range(24):
                minutes = grille[j][h]
                couleur = melanger(PISTE, ACCENT, 0.25 + 0.75 * minutes / plus) if minutes >= 1 else PISTE
                x = 40 + h * pas
                toile.create_rectangle(x + 1, j * 15 + 1, x + pas - 1, j * 15 + 13, fill=couleur, width=0)
        for h in range(0, 24, 3):
            toile.create_text(40 + h * pas + 1, 7 * 15 + 9, text=f"{h} h", fill=ETEINT, font=police(8), anchor="w")
    toile.bind("<Configure>", dessiner)


# =============================================================
#  🎛 STREAM DECK  (l'onglet « Stream Deck » de la page Réglages)
# =============================================================

@methode
def onglet_stream_deck(self, sd):
    if self.serveur is None:
        libelle(sd, f"⚠ Le port {PORT_SERVEUR} est déjà utilisé : la boîte à outils est peut-être déjà ouverte ailleurs.",
                10, ROUGE).pack(fill="x", pady=(0, 8))
    tete = tk.Frame(sd, bg=CARTE)
    tete.pack(fill="x")
    libelle(tete, "Plugin Stream Deck", 13, TEXTE, True).pack(side="left")
    Bouton(tete, "⬇ Installer ou réinstaller le plugin", self.installer_plugin, "principal", petit=True).pack(side="right")
    self.info_plugin = libelle(sd, "", 10, GRIS, largeur=860)
    self.info_plugin.pack(fill="x", pady=(2, 10))
    petit_titre(sd, "Les 4 touches disponibles").pack(fill="x", pady=(0, 4))
    for nom, detail, couleur in (("Capteur", "Affiche une mesure en direct : température ou charge du processeur, de la carte graphique, mémoire, connexion.", CYAN),
                                 ("Micro", "Coupe ou réactive ton micro. La touche devient rouge quand il est coupé.", ROSE),
                                 ("Profil", "Active un profil (Jeu, Travail, Silence).", VIOLET),
                                 ("Musique", "Lecture / pause, morceau suivant ou précédent, volume de la musique.", ORANGE)):
        ligne = tk.Frame(sd, bg=CARTE)
        ligne.pack(fill="x", pady=3)
        led(ligne, couleur).pack(side="left", padx=(0, 10))
        tk.Label(ligne, text=nom, bg=CARTE, fg=TEXTE, font=police(10, True), width=9, anchor="w").pack(side="left", padx=(0, 8))
        libelle(ligne, detail, 10, TEXTE, largeur=720).pack(side="left", fill="x")
    libelle(sd, "Dans le logiciel Stream Deck, ces touches sont dans la catégorie « Capteurs de Crz » (colonne de droite) : "
                "glisse-les sur ton Stream Deck. Le profil « Perfs » est livré avec le plugin.", 9, GRIS, largeur=860).pack(fill="x", pady=(10, 0))
    libelle(sd, "Le plugin parle à la boîte à outils par ce PC seulement (adresse 127.0.0.1) : rien n'est ouvert sur ton réseau.",
            9, GRIS, largeur=860).pack(fill="x", pady=(6, 0))
    self.racine.after(12000, self.afficher_plugin)


@methode
def afficher_plugin(self):
    version = None
    try:
        version = json.loads((DOSSIER_PLUGIN / "manifest.json").read_text(encoding="utf-8")).get("Version")
    except (OSError, ValueError):
        pass
    if version and time.time() - getattr(self, "dernier_appel_local", 0) < 20:
        self.info_plugin.config(text=f"✓ Installé (version {version}) et connecté à la boîte à outils.", fg=VERT)
    elif version:
        self.info_plugin.config(text=f"Installé (version {version}), mais il ne demande rien en ce moment : le logiciel Stream Deck est peut-être fermé.", fg=ORANGE)
    else:
        self.info_plugin.config(text="Pas encore installé sur ce PC. Clique sur le bouton, puis accepte l'installation dans le logiciel Stream Deck.", fg=GRIS)


@methode
def installer_plugin(self):
    self.info_plugin.config(text="Téléchargement du plugin...", fg=GRIS)

    def travail():
        fichier = DOSSIER_APPLI / "com.crz.capteurs.streamDeckPlugin"
        DOSSIER_APPLI.mkdir(parents=True, exist_ok=True)
        fichier.write_bytes(telecharger("com.crz.capteurs.streamDeckPlugin"))
        os.startfile(fichier)   # le logiciel Stream Deck propose de l'installer
        return True

    def ensuite(res):
        if isinstance(res, Exception):
            self.info_plugin.config(text=f"Téléchargement impossible ({res}). Vérifie ta connexion et réessaie.", fg=ORANGE)
        else:
            self.info_plugin.config(text="Téléchargé : le logiciel Stream Deck s'ouvre pour te proposer l'installation.", fg=VERT)
    self.en_fond(travail, ensuite)


# =============================================================
#  ⚙ RÉGLAGES
# =============================================================

@methode
def page_reglages(self, cadre):
    onglets = self.sous_pages["Réglages"] = Onglets(cadre)
    onglets.pack(fill="both", expand=True)
    self.champs_reglages = {}   # clé du réglage -> (sorte, widget)

    def ligne(parent, cle, sorte, titre, aide="", choix=None):
        """Une ligne de réglage : le titre et son explication à gauche, la commande à droite."""
        l = tk.Frame(parent, bg=CARTE)
        l.pack(fill="x", pady=6)
        valeur = REGLAGES.get(cle, REGLAGES_DEFAUT.get(cle))
        if sorte == "oui_non":
            w = Interrupteur(l, valeur)
            w.pack(side="right", padx=(12, 0))
        elif sorte == "choix":
            w = ttk.Combobox(l, values=choix, state="readonly", width=34)
            w.set(valeur if valeur in choix else choix[0])
            w.pack(side="right", padx=(12, 0))
        else:
            if sorte == "dossier":
                def choisir():
                    choisi = filedialog.askdirectory(initialdir=w.get() or str(Path.home()))
                    if choisi:
                        w.delete(0, "end")
                        w.insert(0, str(Path(choisi)))
                Bouton(l, "📁", choisir, petit=True).pack(side="right", padx=(6, 0))
            w = champ(l, {"nombre": 8, "dossier": 34, "liste": 34}[sorte],
                      valeur=", ".join(valeur) if isinstance(valeur, list) else valeur)
            w.pack(side="right", padx=(12, 0), ipady=4)
        textes = tk.Frame(l, bg=CARTE)
        textes.pack(side="left", fill="x", expand=True)
        libelle(textes, titre, 10, TEXTE, True).pack(fill="x")
        if aide:
            libelle(textes, aide, 9, GRIS, largeur=470).pack(fill="x")
        self.champs_reglages[cle] = (sorte, w)

    def barre_enregistrer(parent):
        bas = tk.Frame(parent, bg=CARTE)
        bas.pack(fill="x", side="bottom", pady=(10, 0))
        Bouton(bas, "💾 Enregistrer", self.sauver_reglages, "principal").pack(side="left")
        libelle(bas, "Les changements ne sont pris en compte qu'après « Enregistrer ».", 9, GRIS).pack(side="left", padx=12)

    general = onglets.ajouter("Général")
    barre_enregistrer(general)
    ligne(general, "fermer_vers_icone", "oui_non", "La croix range la fenêtre près de l'horloge",
          "La boîte à outils continue de tourner (temps de jeu, alertes, Stream Deck). Pour vraiment quitter : clic droit sur l'icône.")
    ligne(general, "demarrage_windows", "oui_non", "Lancer au démarrage de Windows", "Elle démarre discrètement, rangée près de l'horloge.")
    ligne(general, "maj_auto", "oui_non", "Installer les mises à jour toute seule", "Vérifié au lancement. Sinon, un bouton apparaît en haut quand une version sort.")
    ligne(general, "accent", "choix", "Couleur des boutons", "Appliquée au prochain lancement.", list(COULEURS_ACCENT))
    ligne(general, "dossier_a_ranger", "dossier", "Dossier à ranger", "Utilisé par Entretien > Ranger.")
    ligne(general, "dossier_medal", "dossier", "Dossier des clips Medal", "Utilisé par Entretien > Nettoyer.")
    ligne(general, "jours_clips", "nombre", "Garder les clips Medal pendant (jours)", "Les clips plus vieux sont proposés au nettoyage.")
    for nom, conseil in (("jour", 80), ("soir", 45), ("nuit", 15)):
        ligne(general, "lum_" + nom, "nombre", f"Luminosité « {nom.capitalize()} » (%)",
              f"Pour la touche Stream Deck « Luminosité » et Santé du PC > Écran. Conseillé : {conseil}.")

    alertes = onglets.ajouter("Alertes")
    barre_enregistrer(alertes)
    ligne(alertes, "notifications", "oui_non", "Notifications Windows",
          "Une bulle près de l'horloge quand la fenêtre n'est pas devant toi : surchauffe, ventilateur arrêté, disque plein, fin de partie.")
    ligne(alertes, "alerte_cpu", "nombre", "Alerte température du processeur (°C)", "Ton i5-13600KF supporte jusqu'à 100 °C. Conseillé : 90.")
    ligne(alertes, "alerte_gpu", "nombre", "Alerte température de la carte graphique (°C)", "Conseillé pour ta RTX 4070 Ti : 83.")
    ligne(alertes, "alerte_disque", "nombre", "Signaler un disque rempli à plus de (%)", "Un SSD trop plein ralentit. Conseillé : 90.")
    ligne(alertes, "seuil_place", "nombre", "Proposer un nettoyage à partir de (Go)",
          "Une fois par jour, je mesure ce qui peut être nettoyé (fichiers temporaires, caches, vieux clips). Rien n'est supprimé sans ton accord.")
    ligne(alertes, "seuil_redemarrage", "nombre", "Conseiller un redémarrage après (jours)",
          "« Arrêter » ne remet pas Windows à zéro (démarrage rapide) : seul « Redémarrer » le fait. Conseillé : 7.")
    libelle(alertes, "Une alerte ne part que si le souci dure une dizaine de secondes, et jamais deux fois de suite pour la même chose.",
            9, GRIS, largeur=860).pack(fill="x", pady=(10, 0))

    jeux = onglets.ajouter("Jeux")
    barre_enregistrer(jeux)
    petit_titre(jeux, "Session gaming (bouton « Lancer la session »)").pack(fill="x", pady=(0, 2))
    ligne(jeux, "mode_performances", "oui_non", "Passer en mode Performances pendant la session", "Le plan d'alimentation d'avant revient à la fin.")
    ligne(jeux, "apps_a_fermer", "liste", "Applis à fermer pour jouer", "Séparées par des virgules. Elles sont relancées à la fin.")
    petit_titre(jeux, "Profil automatique").pack(fill="x", pady=(14, 2))
    ligne(jeux, "auto_profil", "oui_non", "Changer de profil tout seul quand un jeu démarre",
          "Le profil choisi s'active (sans ouvrir d'appli), et le profil d'avant revient quand tu quittes le jeu.")
    ligne(jeux, "profil_en_jeu", "choix", "Profil à activer en jeu", "", list(REGLAGES.get("profils", {})) or ["Jeu"])
    petit_titre(jeux, "Mini-fenêtre").pack(fill="x", pady=(14, 2))
    ligne(jeux, "mini_en_jeu", "oui_non", "Ouvrir la mini-fenêtre pendant les parties",
          "Températures, charge et VRAM de la carte graphique, durée de la partie. Elle se range toute seule à la fin.")
    ligne(jeux, "mini_sauf", "liste", "Sauf dans ces jeux",
          "Un morceau du nom suffit, séparés par des virgules (ex. : ARK, Valheim). Dans ces jeux, elle ne s'ouvre pas toute seule.")
    libelle(jeux, "Pour la rendre plus ou moins visible, choisir les chiffres ou la mettre en colonne : clic droit sur la "
                  "mini-fenêtre. Clic gauche maintenu pour la déplacer, même sur ton deuxième écran.", 9, GRIS, largeur=860).pack(fill="x", pady=(0, 6))
    ligne(jeux, "ping_mini", "oui_non", "Afficher le ping dans la mini-fenêtre",
          "Quand ça lague, elle dit d'où ça vient : « LAG BOX » (câble, Wi-Fi ou PC) ou « LAG LIGNE » (SFR). "
          "Les pics sont notés dans lag.txt, dans le dossier des données.")
    ligne(jeux, "heure_mini", "oui_non", "Afficher l'heure dans la mini-fenêtre",
          "En plein écran, l'horloge de Windows est cachée : pratique pour savoir l'heure sans quitter le jeu.")

    micro_ = onglets.ajouter("Micro")
    barre_enregistrer(micro_)
    libelle(micro_, "Quel micro le bouton Micro doit-il couper ?", 12, TEXTE, True).pack(fill="x")
    libelle(micro_, "Par défaut, c'est le micro principal de Windows. Si tu passes par Voicemeeter, choisis le même micro que le "
                    "« Périphérique d'entrée » de Discord.", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 10))
    self.choix_micro = ttk.Combobox(micro_, state="readonly", width=56, values=["Micro par défaut de Windows"])
    self.choix_micro.set(REGLAGES.get("micro_nom") or "Micro par défaut de Windows")
    self.choix_micro.pack(anchor="w")
    libelle(micro_, "Bon à savoir : ton casque HyperX ignore le « muet » de Windows, donc la boîte à outils coupe le micro en mettant "
                    "son volume à zéro, puis remet le volume d'avant. Elle ne touche jamais au son que tu entends dans le casque.",
            9, GRIS, largeur=860).pack(fill="x", pady=(12, 0))

    def remplir_micros(micros):
        if not isinstance(micros, Exception) and micros:
            self.choix_micro.config(values=["Micro par défaut de Windows"] + [nom for nom, _ in micros])
    self.en_fond(lister_micros, remplir_micros)

    stream_deck = onglets.ajouter("Stream Deck")
    self.onglet_stream_deck(stream_deck)
    onglets.quand_change = lambda nom: nom == "Stream Deck" and self.afficher_plugin()

    apropos = onglets.ajouter("À propos")
    libelle(apropos, f"Boîte à outils de Crz · version {VERSION}", 14, TEXTE, True).pack(fill="x")
    libelle(apropos, "Faite en Python avec tkinter, la librairie de fenêtres livrée avec Python. Tout le code est dans un seul "
                     "fichier, commenté en français : ouvre-le pour voir comment c'est fait.", 10, GRIS, largeur=860).pack(fill="x", pady=(4, 12))
    boutons = tk.Frame(apropos, bg=CARTE)
    boutons.pack(fill="x")
    Bouton(boutons, "✨ Quoi de neuf", self.quoi_de_neuf).pack(side="left", padx=(0, 8))
    Bouton(boutons, "⬇ Chercher une mise à jour", lambda: self.verifier_maj_appli(a_la_main=True)).pack(side="left", padx=(0, 8))
    Bouton(boutons, "🩺 Diagnostic", lambda: self.aller_a("Santé du PC", "Diagnostic")).pack(side="left", padx=(0, 8))
    Bouton(boutons, "📁 Ouvrir le dossier des données", self.ouvrir_dossier_appli).pack(side="left")
    petit_titre(apropos, "Où sont rangées tes données").pack(fill="x", pady=(18, 4))
    for nom, chemin in (("Réglages, statistiques, journal", DOSSIER_APPLI), ("Ce programme", Path(__file__).resolve())):
        l = tk.Frame(apropos, bg=CARTE)
        l.pack(fill="x", pady=2)
        libelle(l, nom, 10, TEXTE, width=30).pack(side="left")
        libelle(l, str(chemin), 10, GRIS).pack(side="left")
    petit_titre(apropos, "Raccourcis").pack(fill="x", pady=(18, 4))
    libelle(apropos, "Ctrl+K : recherche rapide   ·   Échap : fermer un panneau   ·   double-clic sur la mini-fenêtre : rouvrir la boîte à outils",
            10, GRIS).pack(fill="x")


@methode
def sauver_reglages(self):
    nouveaux = {}
    limites = {"alerte_cpu": (50, 105), "alerte_gpu": (50, 100), "alerte_disque": (50, 99), "seuil_place": (1, 500), "seuil_redemarrage": (1, 60), "lum_jour": (0, 100), "lum_soir": (0, 100), "lum_nuit": (0, 100)}
    for cle, (sorte, w) in self.champs_reglages.items():
        if sorte == "oui_non":
            nouveaux[cle] = w.get()
        elif sorte == "choix":
            nouveaux[cle] = w.get()
        elif sorte == "liste":
            nouveaux[cle] = [a.strip() for a in w.get().split(",") if a.strip()]
        elif sorte == "dossier":
            nouveaux[cle] = w.get().strip()
        else:
            valeur = w.get().strip()
            mini, maxi = limites.get(cle, (1, 100000))
            if not valeur.isdigit() or not mini <= int(valeur) <= maxi:
                self.toast(f"« {valeur} » n'est pas valable ici (attendu : un nombre entre {mini} et {maxi})", "alerte")
                w.focus_set()
                return
            nouveaux[cle] = int(valeur)
    micro_choisi = self.choix_micro.get()
    nouveaux["micro_nom"] = "" if micro_choisi.startswith("Micro par défaut") else micro_choisi
    try:
        if nouveaux["demarrage_windows"] != REGLAGES["demarrage_windows"] or nouveaux["demarrage_windows"]:
            regler_demarrage(nouveaux["demarrage_windows"])
    except OSError as e:
        self.toast(f"Lancement au démarrage impossible à régler : {e}", "alerte")
        return
    if nouveaux["fermer_vers_icone"] and not REGLAGES["fermer_vers_icone"]:
        self.creer_icone()
    changement_micro = nouveaux["micro_nom"] != REGLAGES.get("micro_nom", "")
    changement_accent = nouveaux["accent"] != REGLAGES.get("accent", "Cyan")
    REGLAGES.update(nouveaux)
    enregistrer_reglages()
    if changement_micro:
        SON["verifie"] = 0   # le fil du son reprendra le nouveau micro au prochain relevé
    # On met à jour ce qui est affiché dans les autres pages
    self.construire_zones()
    self.btn_nettoyer.activer(False)
    self.info_dossier_rangeur.config(text=f"Dossier à ranger : {DOSSIER_A_RANGER}")
    self.dessiner_etapes()
    self.dessiner_profils()
    self.dessiner_graphique()
    self.toast("Réglages enregistrés" + (" · la nouvelle couleur sera là au prochain lancement" if changement_accent else ""))


# =============================================================
#  📱 ENVOYER AU TÉLÉPHONE  -  un QR code, et le fichier part sur ton Samsung par le Wi-Fi
# =============================================================
import secrets
import urllib.parse

ENVOI_DUREE_MAX = 10 * 60   # secondes : au-delà, le partage s'arrête tout seul


def ip_locale():
    """L'adresse du PC sur le Wi-Fi de la maison (aucun paquet n'est envoyé)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.1.1", 9))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def partager_fichier(fichier, quand_fini):
    """Petit serveur qui ne donne QUE ce fichier, et seulement à qui a le lien secret. Renvoie (serveur, lien)."""
    chemin = f"/{secrets.token_urlsafe(8)}/{urllib.parse.quote(fichier.name)}"

    class Gestion(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != chemin:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(fichier.stat().st_size))
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(fichier.name))
            self.end_headers()
            try:
                with open(fichier, "rb") as f:
                    while bloc := f.read(1024 * 256):
                        self.wfile.write(bloc)
            except OSError:
                return   # téléchargement coupé : on attend le suivant
            quand_fini()

        def log_message(self, *args):
            pass

    serveur = http.server.ThreadingHTTPServer(("0.0.0.0", 0), Gestion)
    serveur.daemon_threads = True
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    return serveur, f"http://{ip_locale()}:{serveur.server_address[1]}{chemin}"


@methode
def onglet_telephone(self, page):
    libelle(page, "Envoyer un fichier au téléphone", 13, TEXTE, True).pack(fill="x")
    libelle(page, "Choisis un fichier (clip, capture, PDF...), scanne le QR code avec l'appareil photo du téléphone : il se "
                  "télécharge. Même Wi-Fi que le PC, rien ne passe par internet.", 9, GRIS, largeur=860).pack(fill="x", pady=(2, 0))
    libelle(page, "Le partage s'arrête dès que le fichier est envoyé, ou au bout de 10 minutes.", 9, GRIS,
            largeur=860).pack(fill="x", pady=(0, 8))
    Bouton(page, "📱 Choisir un fichier", lambda: self.envoyer_au_telephone()).pack(anchor="w")
    libelle(page, "La première fois, Windows peut demander d'autoriser Python sur le réseau : réponds oui, pour le réseau privé "
                  "seulement.", 9, ETEINT, largeur=860).pack(fill="x", pady=(10, 0))


@methode
def envoyer_au_telephone(self, fichier=None):
    if fichier is None:
        choisi = filedialog.askopenfilename(title="Fichier à envoyer au téléphone", parent=self.racine)
        if not choisi:
            return
        fichier = Path(choisi)
    fichier = Path(fichier)
    if not fichier.is_file():
        self.toast("Ce fichier n'existe plus", "alerte")
        return

    def travail():   # la librairie qui dessine les QR codes, installée une fois
        try:
            import qrcode
        except ImportError:
            if not installer_paquets("qrcode"):
                raise RuntimeError("Installation ratée. Dans PowerShell : python -m pip install qrcode")
            import qrcode
        qr = qrcode.QRCode(border=2)
        return qr

    def ensuite(qr):
        if isinstance(qr, Exception):
            self.toast(str(qr), "alerte")
            return
        self.fenetre_qr(fichier, qr)
    self.en_fond(travail, ensuite)


@methode
def fenetre_qr(self, fichier, qr):
    envoye = threading.Event()   # le serveur tourne dans un autre fil : il lève ce drapeau, la fenêtre le surveille
    serveur, lien = partager_fichier(fichier, envoye.set)
    qr.add_data(lien)
    qr.make(fit=True)
    cases = qr.get_matrix()
    f = tk.Toplevel(self.racine, bg=CARTE, padx=20, pady=16)
    f.title("Envoyer au téléphone")
    f.attributes("-topmost", True)
    f.resizable(False, False)
    libelle(f, "Scanne avec l'appareil photo du téléphone", 12, TEXTE, True).pack()
    libelle(f, f"{fichier.name}  ·  {taille_lisible(fichier.stat().st_size)}", 9, GRIS).pack(pady=(2, 10))
    taille = max(4, 280 // len(cases))
    toile = tk.Canvas(f, width=len(cases) * taille, height=len(cases) * taille, bg="white", highlightthickness=0)
    toile.pack()
    for y, ligne in enumerate(cases):
        for x, noir in enumerate(ligne):
            if noir:
                toile.create_rectangle(x * taille, y * taille, (x + 1) * taille, (y + 1) * taille, fill="black", outline="")
    etat = libelle(f, "Même Wi-Fi que le PC. S'arrête tout seul dans 10 min.", 9, GRIS)
    etat.pack(pady=(10, 0))
    debut = time.time()

    def fermer():
        serveur.shutdown()
        serveur.server_close()
        if f.winfo_exists():
            f.destroy()

    def surveiller():
        if not f.winfo_exists():
            return
        if envoye.is_set():
            etat.config(text="✓ Fichier envoyé ! Cette fenêtre se ferme toute seule.", fg=VERT)
            self.racine.after(4000, fermer)
        elif time.time() - debut > ENVOI_DUREE_MAX:
            fermer()
        else:
            self.racine.after(300, surveiller)
    f.protocol("WM_DELETE_WINDOW", fermer)
    f.bind("<Escape>", lambda e: fermer())
    self.fenetre_envoi = (f, lien, envoye)
    surveiller()


# ---------- pubs de Windows (réglages du compte, HKCU : pas besoin d'être admin) ----------
_CDM = r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager"
_ADV = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"
PUBS_WINDOWS = [   # (clé, valeur, ce que ça coupe)
    (_ADV, "Start_IrisRecommendations", "conseils et applis recommandées dans le menu Démarrer"),
    (_CDM, "SubscribedContent-338388Enabled", "suggestions dans le menu Démarrer"),
    (_CDM, "SystemPaneSuggestionsEnabled", "suggestions dans le menu Démarrer"),
    (_CDM, "SubscribedContent-338389Enabled", "conseils et astuces en notification"),
    (_CDM, "SoftLandingEnabled", "conseils et astuces en notification"),
    (_CDM, "SubscribedContent-338387Enabled", "anecdotes et conseils sur l'écran de verrouillage"),
    (_CDM, "RotatingLockScreenOverlayEnabled", "anecdotes et conseils sur l'écran de verrouillage"),
    (_CDM, "SubscribedContent-353694Enabled", "contenu suggéré dans les Paramètres"),
    (_CDM, "SubscribedContent-353696Enabled", "contenu suggéré dans les Paramètres"),
    (_CDM, "SilentInstalledAppsEnabled", "applis sponsorisées installées sans demander"),
    (_ADV, "ShowSyncProviderNotifications", "pubs dans l'Explorateur de fichiers"),
    (r"Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo", "Enabled", "identifiant de publicité"),
    (r"Software\Microsoft\Windows\CurrentVersion\UserProfileEngagement", "ScoobeSystemSettingEnabled", "« finir de configurer Windows »"),
    (r"Software\Microsoft\Windows\CurrentVersion\SearchSettings", "IsDynamicSearchBoxEnabled", "points forts de la recherche"),
    (r"Software\Microsoft\Windows\CurrentVersion\Privacy", "TailoredExperiencesWithDiagnosticDataEnabled", "expériences personnalisées"),
]
FICHIER_PUBS_AVANT = DOSSIER_APPLI / "pubs_windows_avant.json"


def _registre():
    import winreg
    return winreg


def lire_reglage_windows(cle, nom, reg=None):
    reg = reg or _registre()
    try:
        with reg.OpenKey(reg.HKEY_CURRENT_USER, cle) as k:
            return reg.QueryValueEx(k, nom)[0]
    except OSError:
        return None


def etat_pubs_windows(reg=None):
    """(nombre de réglages déjà coupés, total)."""
    return sum(lire_reglage_windows(c, n, reg) == 0 for c, n, _ in PUBS_WINDOWS), len(PUBS_WINDOWS)


def couper_pubs(reg=None):
    """Met chaque réglage à 0 et renvoie les anciennes valeurs (None = n'existait pas), pour pouvoir les remettre."""
    reg = reg or _registre()
    avant = {}
    for cle, nom, _ in PUBS_WINDOWS:
        avant[f"{cle}|{nom}"] = lire_reglage_windows(cle, nom, reg)
        with reg.CreateKeyEx(reg.HKEY_CURRENT_USER, cle, 0, reg.KEY_SET_VALUE) as k:
            reg.SetValueEx(k, nom, 0, reg.REG_DWORD, 0)
    return avant


def remettre_pubs(avant, reg=None):
    reg = reg or _registre()
    for cle_nom, valeur in avant.items():
        cle, nom = cle_nom.split("|", 1)
        try:
            with reg.CreateKeyEx(reg.HKEY_CURRENT_USER, cle, 0, reg.KEY_SET_VALUE) as k:
                if valeur is None:
                    reg.DeleteValue(k, nom)
                else:
                    reg.SetValueEx(k, nom, 0, reg.REG_DWORD, int(valeur))
        except OSError:
            pass


@methode
def afficher_pubs_windows(self):
    if getattr(self, "info_pubs", None) is None or not self.info_pubs.winfo_exists():
        return
    try:
        coupes, total = etat_pubs_windows()
    except ImportError:
        return self.info_pubs.config(text="Disponible seulement sous Windows.", fg=GRIS)
    reste = total - coupes
    if reste == 0:
        self.info_pubs.config(text="Les pubs de Windows sont coupées.", fg=VERT)
    else:
        self.info_pubs.config(text=f"{reste} réglage{'s' if reste > 1 else ''} de pub encore actif{'s' if reste > 1 else ''} sur {total}.", fg=GRIS)


@methode
def couper_pubs_windows(self):
    try:
        avant = couper_pubs()
    except ImportError:
        return self.toast("Disponible seulement sous Windows", "attention")
    except OSError:
        self.afficher_pubs_windows()
        return self.toast("Windows a refusé certains réglages", "attention")
    if not FICHIER_PUBS_AVANT.exists():      # on garde les réglages d'origine, pas ceux d'un 2e clic
        ecrire_json(FICHIER_PUBS_AVANT, avant)
    journal("Pubs de Windows coupées")
    self.afficher_pubs_windows()
    self.toast("Pubs de Windows coupées. Certaines disparaissent après le prochain redémarrage.")


@methode
def remettre_pubs_windows(self):
    avant = charger_json(FICHIER_PUBS_AVANT, None)
    if not avant:
        return self.toast("Rien à remettre : les pubs n'ont pas été coupées depuis la boîte")
    try:
        remettre_pubs(avant)
    except ImportError:
        return self.toast("Disponible seulement sous Windows", "attention")
    FICHIER_PUBS_AVANT.unlink(missing_ok=True)
    journal("Pubs de Windows remises comme avant")
    self.afficher_pubs_windows()
    self.toast("Réglages remis comme avant (certains après le prochain redémarrage)")


# =============================================================
#  👕 CRZ HABILLEMENT  -  l'habillement de la caserne
#  Un 2e espace dans la même fenêtre : « Crz Toolbox ▾ » en haut à gauche
#  fait passer de l'un à l'autre. Pour chaque article (surpantalon, veste...) :
#  la dotation par taille, un renouvellement tous les X mois, les commandes
#  et leurs réceptions (même partielles), et un récap pour Excel.
#  Tout est gardé dans habillement.json, dans le dossier des données.
# =============================================================

import calendar
import csv
import io
import random
import html
import unicodedata
import zipfile
from xml.sax.saxutils import escape as hab_xml
import datetime as dt

FICHIER_HABILLEMENT = DOSSIER_APPLI / "habillement.json"
HAB_JOURS_BIENTOT = 30    # une échéance à 30 jours ou moins passe en « Bientôt »

# Ta dotation de départ (09/12/2026) : surpantalons de feu, renouvelés tous les 6 mois
HAB_DEPART = {
    "articles": [{"id": "a-surpantalon", "nom": "Surpantalon de feu", "periodeMois": 6, "debutCycle": "2026-12-09",
                  "tailles": [{"taille": t, "qte": q} for t, q in
                              (("2XXL", 1), ("2XL", 3), ("2L", 2), ("1XL", 5), ("1L", 3), ("1M", 2))]}],
    "commandes": [],
}

# La liste des agents du centre (menu « Agent » d'e-Atal, 09/12/2026) : mise dans habillement.json au 1er lancement de la 3.8
HAB_AGENTS_EATAL = [
    "BARDY Sebastien", "BOUVARD Gabrielle", "CANO Antoine", "CATENNE Christophe", "CHAPUT Thibaud", "COULLIER Stephane",
    "CROIZIER Antoine", "DANEZ Oceane", "DIERX Gwenael", "GAGNON Alain", "GATIGNOL Frederic", "GHIGONETTO Robin",
    "GIBOIRE Antoine", "GOUPIL Dylan", "GUILLARD Elwann", "GUYOT Aurore", "HUBERT Yvonick", "LEFEUVRE Simon",
    "LEMARCHAND Flavien", "LESAGE Jordan", "LETOURNEUR Theo", "MARET Julie", "MERIENNE Mathieu", "ORY Nathan",
    "PIHERY Adrien", "REDON Clement", "RUBION Emmanuel", "TANFIN Teddy",
]

# Les articles de la dotation « SPV FEMME » d'e-Atal : (code, désignation, dotation initiale, dotation max, tailles vues)
HAB_TAILLES_VESTE = "32C 34C 34M 40L 42C 42M 46XL 48L 72M 80XL 84M 96C 96XL 104XL 108C 116M 120M 128XL".split()
HAB_TAILLES_PANTALON = "38C 46L 54C 72L 72M 76C 76L 76XL 80L 80M 80XC 92XL 96L 100M 112XL 120L 120XL 124M".split()
HAB_CATALOGUE = [
    ("HAVTVE0002", "VESTE", 2, 2, HAB_TAILLES_VESTE),
    ("HAVTPOML0006", "POLO SP MANCHES COURTES HOMME", 1, 1, []),
    ("HAACGAVE0001", "GALON AUTO-AGRIPPANT", 4, 4, []),
    ("HAEIPASP0002-0009", "PANTALON TEXTILE SP", 1, 2, []),
    ("HAEIRA0002", "RANGERS", 1, 1, []),
    ("HAVSCR0001", "RUNNINGS", 1, 1, []),
    ("HAVTPASP0001", "PANTALON", 2, 2, HAB_TAILLES_PANTALON),
    ("HAACPYSP0001", "POLYCOISE", 1, 1, []),
    ("HAVTSW0001", "SWEAT SP", 1, 1, []),
    ("HAEIVESP0002", "VESTE TEXTILE SP", 1, 1, []),
    ("HAVTPOCF0001", "POLO SP MANCHES COURTES FEMME", 2, 2, []),
    ("HAVSVS0001", "VESTE SURVETEMENT", 1, 1, []),
    ("HAVSMS0001", "MAILLOT DE SPORT", 1, 1, []),
    ("HAVTPOLF0001", "POLO SP MANCHES LONGUES FEMME", 2, 2, []),
    ("HAVSPASU0001", "PANTALON SURVETEMENT", 1, 1, []),
    ("HAVTCP0001", "COQUE DE PLUIE AVEC MARQUAGE DOS", 1, 1, []),
    ("HAVSSU0001", "SHORT MULTI SPORTS", 1, 1, []),
    ("HAVTPOML0010", "POLO SP MANCHES LONGUES HOMME", 1, 1, ["XS", "S", "M", "L", "XL", "XXL", "XXXL"]),
    ("HAEIGAAT0002", "GANTS DE PROTECTION PHASE ATTAQUE", 1, 1, [str(n) for n in range(6, 13)]),
    ("HAPDHC0001", "HOUSSE DE PROTECTION CASQUE", 1, 1, []),
    ("HAACEC0001", "ECUSSON SDIS", 4, 4, []),
    ("HAVTCW0001-150 CM", "CEINTURE VILLE 150 CM", 1, 1, []),
    ("HAEIGADE0002", "GANTS DE DEBLAI ET DE TRAVAIL", 1, 1, []),
    ("HAVTBLCV0002", "INSERT BLOUSON COUPE VENT", 1, 1, []),
    ("HAVTBLCV0003", "BLOUSON COUPE VENT (SOFTSHELL) AVEC MARQUAGE DOS", 1, 1, []),
    ("HAEI0019", "BOUCHONS D'OREILLES A CORDON SDIS 35", 1, 1, []),
]


def hab_catalogue_depart():
    return [{"id": hab_id("c"), "code": code, "nom": nom, "init": init, "max": maxi, "tailles": list(tailles)}
            for code, nom, init, maxi, tailles in HAB_CATALOGUE]


def hab_remettre_aux_agents(hab):
    """Une commande pour un agent reçue en entier : l'article s'ajoute à sa fiche (une seule fois)."""
    for c in hab.get("commandes", []):
        if not c.get("agent") or c.get("remis") or hab_recu(c) < int(c.get("qte", 0)):
            continue
        a = next((a for a in hab.get("agents", []) if hab_sans_accents(a["nom"]) == hab_sans_accents(c["agent"])), None)
        if a is None:
            continue
        date = max((r.get("date", "") for r in c.get("receptions", [])), default="")
        a.setdefault("articles", []).append({"article": c.get("article", ""), "taille": c.get("taille", ""), "qte": int(c["qte"]), "date": date})
        c["remis"] = True


def hab_retenir_taille(hab, article, taille):
    """Une taille (ou un article) tapée à la main est gardée dans le catalogue, pour être proposée la fois suivante.
    Les articles de la dotation collective gardent leurs propres tailles."""
    article, taille = " ".join(str(article or "").split()), str(taille or "").strip()
    if not article:
        return
    cle = hab_sans_accents(article)
    if any(hab_sans_accents(a.get("nom", "")) == cle for a in hab.get("articles", [])):
        return
    cat = hab.setdefault("catalogue", [])
    c = next((c for c in cat if hab_sans_accents(c.get("nom", "")) == cle), None)
    if c is None:
        c = {"id": hab_id("c"), "code": "", "nom": article, "init": 1, "max": 1, "tailles": []}
        cat.append(c)
    if taille and taille.upper() not in (t.upper() for t in c.setdefault("tailles", [])):
        c["tailles"].append(taille)


def hab_agents_depart():
    return [{"id": hab_id("g"), "nom": n, "grade": "", "notes": "", "articles": []} for n in HAB_AGENTS_EATAL]


def hab_tailles_connues(nom_article, articles=(), catalogue=()):
    """Les tailles proposées pour un article : celles du catalogue + celles de tes Articles."""
    cle = hab_sans_accents(nom_article)
    tailles = [t for c in catalogue if hab_sans_accents(c.get("nom", "")) == cle for t in c.get("tailles", [])]
    for a in articles:
        if hab_sans_accents(a.get("nom", "")) == cle:
            tailles += [t["taille"] for t in a.get("tailles", []) if t["taille"] not in tailles]
    return tailles

MASQUES_ICONES.update({
    ("users", 14): "eNpjYGBgYmBgYGSAAkYGXU92Bpkt5UyMjECZyrsHL0lxBRxYwMDMxKDwQIphyiyghptKQCnN2wwM5auAWq5qgcyYd27+MwNmlfk7gGxGFgavLEkGxTNzBcCm8JrbaoDtYQbCpGt7N57fLMhhzgIUSXhhDJSYcNrw1AUPBqE7OgysLEwMm2sZPJ9qR55hYGFgYGH2vsrA0L/OoYSJGWSEagsDk1MFAwoAABj5J4Q=",
    ("users", 16): "eNpjYGBgYAYjIGBkgAAuLiCzvIgXLMDE0Pb0aTsDY+WJh7KMTECVmW/MzN5kAmU2rGdgAfKPZDEwZB1h4GG1uQcUZGGYtZOBYecsILPiHFAzI6PEjcuXb0gwmpX89ADZw8TAGhjIysi4+oQ7yHwg4lJX5wLbywrisnffe/DgXhc7xEFMnOdPGLKwGJ44z7HyQg5Qc/dFiBsvdOtmPJvFIPhYD6SNlUH3ORuD6Fsnj/eMjCBTGRk/ubIwrFuulArxFSNDmgIDo5s/AxoAAFWjMm0=",
    ("shirt", 14): "eNotjjEOglAQRGc/5KOJGEOjRioKsILCE3AUY6IhXgapuQB8TkFBBwXUFFoZtaZ2QafYtzPZ7C4A8iSR9AgsK64GH/CHKragqyJIStMsk6BQutMLGFnfZwZE78jO5nHX5WJ3EmmTzAUgZrcmBcnTew1Ng/m88mqg3oBh1gaDVu3PtTuasB3d8h82ls4ymilcfA7jT/uXBYKg4yNXKr+fwYc4CKPLJQq5wReHJirX",
    ("shirt", 16): "eNo1j7sOglAMhv/DIcQ3YDO+ALMjysTEzspkHBgdHJycJCTeFhIcvAyG0YlNnsAVOS/gJmFigcTqwbZp+zVt04IB0MkxnRJGOgyKB1QVjyIYEtpt4jUmYDZe0trguQ/M6zCs54Cfc/a0eA9OmjrocevJkC0BhVZ93TID3FJMoXGuYSJKl+rG7QIVZPu7QaghOErexARQld1J8vasyPjnLq6pzhj1dXNRDA6y1VXy7D1gJP3X4st0R1TlQuTVgf/uol9HY5LRL/0AqKM5OQ==",
    ("truck", 14): "eNpjYGQAAyjFoG9kZGjCAeU2Pz155uTFk0JMzEBO4H1hkNjyZWCpvCUMrAwsDF4fTy1iYGbMWMPIwsDMkLjf6MhcBpbM1QwgXvJqBrZbJQyZaxjZWVgYk9azskg9tc2EaE9YBSQW52UfFKibJMWbvb2hSXB/lszBa7+/P7hw6/3vf9cOyzCwSFZPlpMUF++tkWSFuw/qWEZGFhYmRhDJyMgAAP0SLjY=",
    ("truck", 16): "eNpjYGJkAAEmBghgZEBjSJ25e/fenQdzGViYQVzJ66tsHOzsXJ5OhShxfwlR5vjZ1poBaJbjNUZmZmZWZosft743M7AyON0CqWNmsL3PqPItiYEFzr/LyGD+3wUkz8jKBOIzsTOEfFRxvMkCNI2dxeE+yE133N1uMzDEqzAw6FyQi2VguOlq8HXmwfsPp03c+Pf+o8PTPhkweC06/uDh4sXzJt9/dHyRJ9hNIPUMDCD1QC4TyDwWIABRYF8yQigmFpBaAN1pOms=",
    ("package", 14): "eNpjYGBgYmFgYGRgZmIAAkYg2+HICXcGBhZGEF9r1Wk/t2MbDIFMJrm6fUUgpVl722SZGNb8r2FgYGVlYCj9v5mBYVPunHNRDAyhpxfG72Vg2O7F4LBj07q9zgxWBxgYtoYBdS0CKmJx3weUc2bgZaruZuRlMAbKbV/CxcDYOpWJgXXGHgYm6annchnKOxhSz8yVAVmvt3H3zv3bt5vBXOZy/LQ3AwMz2GVMzCAS7GoAB4EvJw==",
    ("package", 16): "eNpjYGBgYGQBEgwsjAwQwMzAoLpltw5UhImBQWDimyk9b2aJgjiMDIzZz3cAJVU3vCphYWBkdLh83wyoFGiE3q2bDowMvR8v1wsCzWTgr730eiYDQ98szf2PixgZch4e0u6cz8DQv5SBwePc6eOXfBgYpoD4S5jYGRg2H2JgYGeaDOT3zmVkZ2fons3Azs7UM4+BYcYesMxikKo1yxgYHa4eswfqXMLAYL7/lhMjIwNH9bPNcu0zJFa/aOEBWgt0r+jMxy9fP14oDXY82HeaazYaIHyI7F8AajQ+3A==",
    ("plus", 14): "eNpjYAABJiYGHICJwcWFAS7LwtA3B0hAZFg4WBonAQm4bHkHXE9rU9OhU01NrS4go10mTZx08gKQgJsEU4lpCrIN6LZjuA0qAwAsORKq",
    ("plus", 16): "eNpjYAADJiYGPICRQU4GSMABC8PMhUACiT9xEZzPyMLCwTJlMZBgQWjpmAVlMDHITps4edKF65MmT5wmC7JXZt6ixYuu3wUS82QYmNDVYzUPxT4s7kF3LyaA+xcABQkX+A==",
})


# ---------- les dates (gardées en AAAA-MM-JJ, montrées en JJ/MM/AAAA) ----------

def hab_aujourdhui():
    return dt.date.today().isoformat()


def hab_fr(iso):
    """« 2026-12-09 » -> « 09/12/2026 »."""
    try:
        a, m, j = str(iso).split("-")
        return f"{j}/{m}/{a}"
    except ValueError:
        return ""


def hab_lire_date(texte):
    """« 09/12/2026 », « 9/12/26 » ou « 2026-12-09 » -> « 2026-12-09 ». None si la date n'existe pas."""
    texte = str(texte).strip()
    for forme in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return dt.datetime.strptime(texte, forme).date().isoformat()
        except ValueError:
            pass
    return None


def hab_ajouter_mois(iso, mois):
    """La même date, `mois` mois plus tard (le 31 devient le dernier jour du mois s'il le faut)."""
    d = dt.date.fromisoformat(iso)
    total = d.month - 1 + int(mois)
    annee, mois_ = d.year + total // 12, total % 12 + 1
    return dt.date(annee, mois_, min(d.day, calendar.monthrange(annee, mois_)[1])).isoformat()


def hab_jours(iso, aujourdhui=None):
    return (dt.date.fromisoformat(iso) - dt.date.fromisoformat(aujourdhui or hab_aujourdhui())).days


def hab_pluriel(n, mot):
    return f"{n} {mot}{'s' if n > 1 else ''}"


# ---------- les calculs (les mêmes que la version web) ----------

def hab_recu(c):
    return sum(int(r.get("qte", 0)) for r in c.get("receptions", []))


def hab_stats(a, commandes, aujourdhui=None):
    """Le cycle en cours d'un article : par taille (dotation, commandé, reçu, reste, à commander), totaux,
    échéance et état (Renouvelé, En retard, Bientôt, Normal). Seules les commandes passées depuis le début du cycle comptent."""
    du_cycle = [c for c in commandes if c.get("articleId") == a["id"] and c.get("date", "") >= a["debutCycle"]]
    tailles = []
    for t in a.get("tailles", []):
        cs = [c for c in du_cycle if c.get("taille") == t["taille"]]
        cm, rc, q = sum(int(c.get("qte", 0)) for c in cs), sum(hab_recu(c) for c in cs), int(t.get("qte", 0))
        tailles.append({"taille": t["taille"], "qte": q, "cm": cm, "rc": rc, "reste": max(q - rc, 0), "acmd": max(q - cm, 0)})
    tot = sum(t["qte"] for t in tailles)
    rc = sum(min(t["rc"], t["qte"]) for t in tailles)
    cm = sum(min(t["cm"], t["qte"]) for t in tailles)
    ech = hab_ajouter_mois(a["debutCycle"], a["periodeMois"])
    j = hab_jours(ech, aujourdhui)
    fini = bool(tot) and rc >= tot
    if fini:
        etat, couleur = "Renouvelé", VERT
    elif j < 0:
        etat, couleur = "En retard", ROUGE
    elif j <= HAB_JOURS_BIENTOT:
        etat, couleur = "Bientôt", ORANGE
    else:
        etat, couleur = "Normal", VERT
    return {"t": tailles, "tot": tot, "rc": rc, "cm": cm, "att": max(cm - rc, 0), "acmd": max(tot - cm, 0),
            "ech": ech, "j": j, "etat": etat, "couleur": couleur, "fini": fini}


def hab_global(articles, commandes, aujourdhui=None):
    tous = [(a, hab_stats(a, commandes, aujourdhui)) for a in articles]
    restants = sorted((x for x in tous if not x[1]["fini"]), key=lambda x: x[1]["j"])
    return {"tous": tous, "tot": sum(s["tot"] for _, s in tous), "rc": sum(s["rc"] for _, s in tous),
            "att": sum(s["att"] for _, s in tous), "acmd": sum(s["acmd"] for _, s in tous),
            "prochain": restants[0] if restants else None}


def hab_texte_relance(articles, commandes, aujourdhui=None, centre="CIS Acigné"):
    """Les commandes pas entièrement reçues, en texte simple à coller dans un mail ou un SMS au magasin. "" s'il n'y en a pas."""
    jour = aujourdhui or hab_aujourdhui()
    noms = {a["id"]: a["nom"] for a in articles}
    lignes = []
    for c in sorted(commandes, key=lambda c: c.get("date", "")):
        reste = int(c.get("qte", 0)) - hab_recu(c)
        if reste <= 0:
            continue
        t = f"- {hab_nom_commande(c, noms)}"
        if c.get("taille"):
            t += f" taille {c['taille']}"
        t += f" : {reste} pièce{'s' if reste > 1 else ''}"
        if hab_recu(c):
            t += f" (sur {c.get('qte')})"
        if c.get("agent"):
            t += f", pour {c['agent']}"
        if c.get("date"):
            t += f", commandée le {hab_fr(c['date'])}"
        if c.get("dih"):
            t += f" ({c['dih']})"
        lignes.append(t)
    if not lignes:
        return ""
    return "\n".join(["Bonjour,", "", f"Voici les commandes d'habillement du {centre} pas encore livrées au {hab_fr(jour)} :", ""]
                     + lignes + ["", "Pouvez-vous me dire où elles en sont ?", "Merci, bonne journée."])


def hab_a_faire(g, demandes=()):
    """[(niveau, texte, bouton, action)] : échéances dépassées ou proches, pièces à commander, livraisons attendues.
    action = ("articles",) / ("reste", id_article) / ("commandes",)"""
    points = []
    for a, s in g["tous"]:
        if s["fini"]:
            continue
        if s["j"] < 0:
            points.append(("alerte", f"{a['nom']} : échéance dépassée de {-s['j']} j", "Voir", ("articles",)))
        elif s["j"] <= HAB_JOURS_BIENTOT:
            points.append(("attention", f"{a['nom']} : échéance dans {s['j']} j", "Voir", ("articles",)))
        if s["acmd"]:
            points.append(("info", f"{a['nom']} : {hab_pluriel(s['acmd'], 'pièce')} à commander", "Commander", ("reste", a["id"])))
    if g["att"]:
        points.append(("info", f"{hab_pluriel(g['att'], 'pièce')} en attente de livraison", "Voir", ("commandes",)))
    en_cours = sum(1 for d in demandes if hab_demande_en_cours(d))
    if en_cours:
        points.append(("info", f"{hab_pluriel(en_cours, 'demande')} e-Atal pas encore livrée{'s' if en_cours > 1 else ''}", "Voir", ("historique",)))
    return points


def hab_lignes_recap(articles, commandes, aujourdhui=None):
    lignes = []
    for a in articles:
        s = hab_stats(a, commandes, aujourdhui)
        lignes += [[a["nom"], t["taille"], t["qte"], t["cm"], t["rc"], t["reste"], hab_fr(s["ech"])] for t in s["t"]]
    return lignes


def hab_nom_commande(c, noms):
    """L'article d'une commande : un article de la dotation collective (articleId) ou du catalogue, pour un agent."""
    return c.get("article") or noms.get(c.get("articleId"), "Article supprimé")


def hab_csv(articles, commandes, aujourdhui=None):
    """Le récap pour Excel : point-virgule et BOM, pour qu'Excel (en français) ouvre les colonnes et les accents tout seul."""
    noms = {a["id"]: a["nom"] for a in articles}
    lignes = [["Article", "Taille", "Dotation", "Commandé (cycle)", "Reçu (cycle)", "Reste", "Échéance"],
              *hab_lignes_recap(articles, commandes, aujourdhui), [], ["Commandes"],
              ["Date", "Article", "Taille", "Qté", "N° bon", "Reçu", "Réceptions", "Notes"]]
    for c in sorted(commandes, key=lambda c: c.get("date", "")):
        lignes.append([hab_fr(c.get("date")), hab_nom_commande(c, noms), c.get("taille", ""), c.get("qte", ""),
                       c.get("bon", ""), hab_recu(c),
                       ", ".join(f"{r['qte']} le {hab_fr(r['date'])}" for r in c.get("receptions", [])), c.get("notes", "")])
    sortie = io.StringIO()
    csv.writer(sortie, delimiter=";", lineterminator="\r\n").writerows(lignes)
    return "﻿" + sortie.getvalue()


def hab_feuilles(articles, commandes, aujourdhui=None, demandes=(), agents=(), catalogue=()):
    """Tout l'habillement en 4 feuilles : [(nom, lignes)], la 1re ligne de chaque feuille = les titres."""
    noms = {a["id"]: a["nom"] for a in articles}
    articles_l = [["Article", "Renouvellement (mois)", "Début du cycle", "Échéance", "État", "Taille", "Dotation"]]
    for a in articles:
        st = hab_stats(a, commandes, aujourdhui)
        for t in a.get("tailles", []):
            articles_l.append([a["nom"], int(a["periodeMois"]), hab_fr(a["debutCycle"]), hab_fr(st["ech"]), st["etat"], t["taille"], int(t["qte"])])
    cmd_l = [["Date", "Article", "Taille", "Quantité", "N° de bon", "Reçu", "Reste", "État", "Notes", "Pour", "N° e-Atal", "État e-Atal"]]
    rec_l = [["Date de réception", "Article", "Taille", "Quantité reçue", "N° de bon", "Commandé le", "Pour"]]
    for c in sorted(commandes, key=lambda c: c.get("date", "")):
        q, r = int(c.get("qte", 0)), hab_recu(c)
        cmd_l.append([hab_fr(c.get("date")), hab_nom_commande(c, noms), c.get("taille", ""), q,
                      c.get("bon", ""), r, max(q - r, 0), "Reçue" if r >= q else ("Partielle" if r else "En attente"), c.get("notes", ""),
                      c.get("agent") or "Dotation collective", c.get("dih", ""), hab_etat_eatal(c, demandes)])
        for x in c.get("receptions", []):
            rec_l.append([hab_fr(x.get("date")), hab_nom_commande(c, noms), c.get("taille", ""),
                          int(x.get("qte", 0)), c.get("bon", ""), hab_fr(c.get("date")), c.get("agent") or "Dotation collective"])
    recap = [["Article", "Taille", "Dotation", "Commandé (cycle)", "Reçu (cycle)", "Reste", "Échéance"],
             *hab_lignes_recap(articles, commandes, aujourdhui)]
    hist = [["N° e-Atal", "N° Atal", "Saisie le", "Nature", "Objet", "Agent", "Description", "État", "Livraison", "Dernière modif.", "Article", "Taille"]]
    for d in sorted(demandes, key=lambda d: (d.get("saisie", ""), d.get("num", "")), reverse=True):
        hist.append([d.get("num", ""), d.get("atal", ""), hab_fr(d.get("saisie")), d.get("nature", ""), d.get("objet", ""),
                     d.get("agent", ""), d.get("description", ""), d.get("etat", ""), d.get("livraison", ""), hab_fr(d.get("modif")),
                     d.get("article", ""), d.get("taille", "")])
    ag = [["Agent", "Grade", "Article", "Taille", "Quantité", "Remis le", "Notes"]]
    for a in sorted(agents, key=lambda a: hab_sans_accents(a.get("nom", ""))):
        for x in a.get("articles", []) or [{}]:
            ag.append([a.get("nom", ""), a.get("grade", ""), x.get("article", ""), x.get("taille", ""), x.get("qte", ""),
                       hab_fr(x.get("date")), a.get("notes", "")])
    par_article = [["Article", "Taille", "Pièces", "Agents"]]
    for (article, taille), c in sorted(hab_par_article(agents).items(), key=lambda k: (hab_sans_accents(k[0][0]), k[0][1])):
        par_article.append([article, taille, c["nb"], ", ".join(c["noms"])])
    cat = [["Code", "Article", "Dotation initiale", "Dotation max", "Tailles"]]
    for c in catalogue:
        cat.append([c.get("code", ""), c.get("nom", ""), c.get("init", ""), c.get("max", ""), " ".join(c.get("tailles", []))])
    return [("Récap", recap), ("Articles", articles_l), ("Commandes", cmd_l), ("Réceptions", rec_l), ("Historique e-Atal", hist),
            ("Agents", ag), ("Tailles par article", par_article), ("Catalogue", cat)]


def hab_xlsx(feuilles):
    """Un vrai fichier Excel (.xlsx), sans librairie : quelques fichiers XML dans un zip. Titres en gras, colonnes élargies."""
    def colonne(i):
        nom = ""
        i += 1
        while i:
            i, r = divmod(i - 1, 26)
            nom = chr(65 + r) + nom
        return nom

    def feuille(lignes):
        larg = {}
        rangs = []
        for y, ligne in enumerate(lignes, 1):
            cellules = []
            for x, v in enumerate(ligne):
                if v is None or v == "":
                    continue
                ref = f"{colonne(x)}{y}"
                style = ' s="1"' if y == 1 else ""
                larg[x] = max(larg.get(x, 8), min(len(str(v)) + 2, 60))
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    cellules.append(f'<c r="{ref}"{style}><v>{v}</v></c>')
                else:
                    cellules.append(f'<c r="{ref}" t="inlineStr"{style}><is><t xml:space="preserve">{hab_xml(str(v))}</t></is></c>')
            rangs.append(f'<row r="{y}">{"".join(cellules)}</row>')
        cols = "".join(f'<col min="{x + 1}" max="{x + 1}" width="{w}" customWidth="1"/>' for x, w in sorted(larg.items()))
        gel = '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
        return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f'{gel}{"<cols>" + cols + "</cols>" if cols else ""}<sheetData>{"".join(rangs)}</sheetData></worksheet>')

    ns = 'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"'
    sortie = io.BytesIO()
    with zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                   + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                             for i in range(1, len(feuilles) + 1)) + "</Types>")
        z.writestr("_rels/.rels", f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships {ns}>'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{hab_xml(nom)}" sheetId="{i}" r:id="rId{i}"/>' for i, (nom, _) in enumerate(feuilles, 1))
                   + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships {ns}>'
                   + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
                             for i in range(1, len(feuilles) + 1))
                   + f'<Relationship Id="rId{len(feuilles) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
        z.writestr("xl/styles.xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
                   '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
                   '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
                   '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                   '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
                   '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
                   '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
        for i, (_, lignes) in enumerate(feuilles, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", feuille(lignes))
    return sortie.getvalue()


# ---------- e-Atal (le portail du SDIS : e-HOM > Suivi de mes demandes) ----------
# La boîte ne se connecte pas à e-Atal : tu copies la page (Ctrl+A, Ctrl+C) ou tu ouvres un fichier exporté,
# et on y retrouve chaque demande par son n° e-Atal (DIH...). Réimporter met à jour l'état et la livraison.

HAB_GRADES = {"service", "dotation", "agent", "spv", "spp", "pats", "sssm", "jsp", "homme", "femme"}
HAB_ETATS = (("prise en compte", "Prise en compte"), ("cloturee", "Clôturée"), ("en cours", "En cours"), ("annulee", "Annulée"),
             ("refusee", "Refusée"), ("transmise", "Transmise"), ("validee", "Validée"), ("a valider", "À valider"))


def hab_sans_accents(texte):
    """Même longueur que le texte d'origine (un caractère pour un caractère), en minuscules et sans accents."""
    return "".join(unicodedata.normalize("NFD", ch)[0] for ch in texte).lower()


def hab_iso(jjmmaaaa):
    j, m, a = jjmmaaaa.split("/")
    return f"{a}-{m}-{j}"


def hab_lire_eatal(texte):
    """Retrouve les demandes dans le texte copié depuis e-Atal (ou lu dans un fichier exporté). Une demande commence à son n° DIH."""
    texte = texte.replace("\xa0", " ").replace("\r", "")
    debuts = [m.start() for m in re.finditer(r"\bDIH\d{6,}", texte)]
    demandes, vus = [], set()
    for i, debut in enumerate(debuts):
        seg = texte[debut: debuts[i + 1] if i + 1 < len(debuts) else len(texte)]
        bas = hab_sans_accents(seg)
        num = re.match(r"DIH\d+", seg).group(0)
        if num in vus:
            continue
        vus.add(num)
        d = {"num": num, "atal": "", "saisie": "", "heure": "", "nature": "", "objet": "", "agent": "", "description": "",
             "etat": "", "livraison": "", "modif": ""}
        m = re.search(r"\bDF\d{6,}", seg)
        if m:
            d["atal"] = m.group(0)
        m_nat = re.search(r"habillement(\s+hors\s+dotation)?", bas)
        if m_nat:
            d["nature"] = "Habillement hors dotation" if m_nat.group(1) else "Habillement"
        # État et livraison : de préférence dans la case juste avant la nature
        zone = bas[(m.end() if m else 0): (m_nat.start() if m_nat and m_nat.start() > (m.end() if m else 0) else len(bas))]
        for cherche in (zone, bas):
            etat = next((nom for cle, nom in HAB_ETATS if cle in cherche), "")
            if etat:
                d["etat"] = etat
                break
        for cherche in (zone, bas):
            if "livree totalement" in cherche or "livre totalement" in cherche:
                d["livraison"] = "Livrée"
            elif "partiel" in cherche:
                d["livraison"] = "Partielle"
            elif "refusee" in cherche and cherche is zone:
                d["livraison"] = "Refusée"
            elif "non livree" in cherche or "en attente" in cherche:
                d["livraison"] = "En attente"
            if d["livraison"]:
                break
        m_saisie = re.search(r"saisie\s+(\d{2}/\d{2}/\d{4})(?:\s+(\d{1,2}:\d{2}))?", bas) or re.search(r"(\d{2}/\d{2}/\d{4})(?:\s+(\d{1,2}:\d{2}))?", bas)
        if m_saisie:
            d["saisie"], d["heure"] = hab_iso(m_saisie.group(1)), m_saisie.group(2) or ""
        dates = re.findall(r"(\d{2}/\d{2}/\d{4})", seg)
        if dates:
            d["modif"] = hab_iso(dates[-1])
        # Objet : entre la date de saisie et « Service » (le bénéficiaire)
        i_service = bas.find("service", m_saisie.end() if m_saisie else 0)
        if m_saisie and i_service > 0:
            d["objet"] = " ".join(seg[m_saisie.end():i_service].split())
        # Bénéficiaire : « Service Dotation Agent / Acigne SPV HOMME / NOM Prénom », jusqu'aux réponses (« Le  Action »)
        m_rep = re.search(r"\ble\s+action\b", bas[i_service:]) if i_service > 0 else None
        centre = ""
        if i_service > 0:
            fin_benef = i_service + m_rep.start() if m_rep else len(seg)
            mots = [w for w in seg[i_service:fin_benef].split() if hab_sans_accents(w) not in HAB_GRADES]
            if mots:
                centre, d["agent"] = mots[0], " ".join(mots[1:])
        # Description : après le lieu de livraison (le centre), avant le contact (« Nom »)
        if m_rep:
            apres = i_service + m_rep.end()
            i_nom = bas.find("nom", apres)
            zone_desc = seg[apres: i_nom if i_nom > 0 else len(seg)]
            zbas = hab_sans_accents(zone_desc)
            i_lieu = zbas.rfind(hab_sans_accents(centre)) if centre else -1
            if i_lieu >= 0:
                d["description"] = " ".join(zone_desc[i_lieu + len(centre):].split()).lstrip("é ").strip()
            else:
                m_b = re.search(r"bonjour", zbas)
                d["description"] = " ".join(zone_desc[m_b.start():].split()) if m_b else ""
        demandes.append(d)
    return demandes


def hab_lignes_xlsx(brut):
    balise = lambda nom: rf"(?:\w+:)?{nom}"
    texte_de = lambda bloc: "".join(re.findall(rf"<{balise('t')}(?:\s[^>]*)?>(.*?)</{balise('t')}>", bloc, re.S))
    lignes = []
    with zipfile.ZipFile(io.BytesIO(brut)) as z:
        noms = z.namelist()
        bas = {n.lower(): n for n in noms}
        partages = []
        chemin_partages = bas.get("xl/sharedstrings.xml")
        if chemin_partages is None:   # le nom exact est dans les liens du classeur
            for n in noms:
                if n.lower().endswith("workbook.xml.rels"):
                    lien = next((r for r in re.findall(r"<(?:\w+:)?Relationship\b[^>]*>", z.read(n).decode("utf-8", "replace"))
                                 if "sharedstrings" in r.lower()), "")
                    m = re.search(r'Target="([^"]+)"', lien)
                    if m:
                        cible = m.group(1).lstrip("/")
                        chemin_partages = bas.get(cible.lower()) or bas.get(("xl/" + cible).lower())
        if chemin_partages:
            xml = z.read(chemin_partages).decode("utf-8", "replace")
            partages = [texte_de(si) for si in re.findall(rf"<{balise('si')}(?:\s[^>]*)?>(.*?)</{balise('si')}>", xml, re.S)]
        feuilles = sorted((n for n in noms if re.match(r"xl/worksheets/[^/]+\.xml$", n, re.I)),
                          key=lambda n: int(re.sub(r"\D", "", n) or 0))
        for nom in feuilles:
            xml = z.read(nom).decode("utf-8", "replace")
            for rangee in re.findall(rf"<{balise('row')}(?:\s[^>]*)?>(.*?)</{balise('row')}>", xml, re.S):
                cases = {}
                for attrs, contenu in re.findall(rf"<{balise('c')}(\s[^>]*?)(?:/>|>(.*?)</{balise('c')}>)", rangee, re.S):
                    ref = re.search(r'\br="([A-Z]+)', attrs)
                    x = len(cases) if not ref else sum((ord(ch) - 64) * 26 ** k for k, ch in enumerate(reversed(ref.group(1)))) - 1
                    v = re.search(rf"<{balise('v')}>(.*?)</{balise('v')}>", contenu or "", re.S)
                    genre = re.search(r'\bt="(\w+)"', attrs)
                    genre = genre.group(1) if genre else ""
                    if genre == "s" and v:
                        i = int(v.group(1))
                        valeur = partages[i] if i < len(partages) else ""
                    elif genre == "inlineStr":
                        valeur = texte_de(contenu or "")
                    else:
                        valeur = v.group(1) if v else ""
                    cases[x] = html.unescape(valeur)
                lignes.append([cases.get(x, "") for x in range(max(cases) + 1)] if cases else [])
    return lignes


def hab_lignes_fichier(chemin):
    """Les lignes (listes de cases) d'un fichier exporté d'e-Atal : Excel (.xls ou .xlsx), page web, CSV ou texte."""
    brut = Path(chemin).read_bytes()
    if brut[:2] == b"PK":   # .xlsx (Excel, ou un export fait par un autre logiciel : balises avec préfixe « x: » possibles)
        return hab_lignes_xlsx(brut)
    if brut[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":   # ancien Excel (.xls) : lu avec xlrd, installé au 1er usage
        try:
            import xlrd
        except ImportError:
            if not installer_paquets("xlrd"):
                raise RuntimeError("installation de xlrd ratée. Dans PowerShell : python -m pip install xlrd")
            import xlrd
        classeur = xlrd.open_workbook(file_contents=brut)
        lignes = []
        for feuille in classeur.sheets():
            for y in range(feuille.nrows):
                cases = []
                for case in feuille.row(y):
                    if case.ctype == xlrd.XL_CELL_DATE:
                        a, mo, j, h, mi, _ = xlrd.xldate_as_tuple(case.value, classeur.datemode)
                        cases.append(f"{j:02d}/{mo:02d}/{a}" + (f" {h:02d}:{mi:02d}" if h or mi else ""))
                    elif case.ctype == xlrd.XL_CELL_NUMBER:
                        cases.append(str(int(case.value)) if float(case.value).is_integer() else str(case.value))
                    else:
                        cases.append(str(case.value))
                lignes.append(cases)
        return lignes
    for codage in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            texte = brut.decode(codage)
            break
        except UnicodeDecodeError:
            continue
    if re.search(r"<t[dr][\s>]", texte, re.I):   # page web ou .xls qui est en fait du HTML
        lignes = []
        for rangee in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", re.sub(r"(?is)<(script|style).*?</\1>", " ", texte)):
            cases = re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", rangee)
            lignes.append([" ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<br\s*/?>", "\n", c))).split("\n")).strip() for c in cases])
        return lignes
    sep = ";" if texte.count(";") > texte.count("\t") else "\t"
    return [list(l) for l in csv.reader(io.StringIO(texte), delimiter=sep)]


def hab_texte_fichier(chemin):
    return "\n".join("\t".join(l) for l in hab_lignes_fichier(chemin))


def hab_etat_de(texte):
    bas = hab_sans_accents(texte)
    return next((nom for cle, nom in HAB_ETATS if cle in bas), "")


def hab_livraison_de(texte):
    bas = hab_sans_accents(texte)
    if "totalement" in bas or bas.strip() in ("livree", "livre"):
        return "Livrée"
    if "partiel" in bas:
        return "Partielle"
    if "refus" in bas:
        return "Refusée"
    if "non livree" in bas or "attente" in bas or "a livrer" in bas:
        return "En attente"
    return ""


def hab_lire_tableau(lignes):
    """Un export en colonnes (une demande par ligne) : on trouve les colonnes d'après la ligne de titres.
    Renvoie [] si ce n'est pas un tableau de ce genre (le texte copié de la page passe alors par hab_lire_eatal)."""
    titres, debut = None, 0
    for y, l in enumerate(lignes[:30]):
        bas = [hab_sans_accents(c) for c in l]
        if sum(1 for c in bas if any(m in c for m in ("objet", "etat", "livraison", "nature", "beneficiaire", "description",
                                                     "demande le", "e-atal", "demandeur"))) >= 3:
            titres, debut = bas, y + 1
            break
    if titres is None:
        return []

    def colonne(*mots, sauf=()):
        return next((x for x, c in enumerate(titres) if any(m in c for m in mots) and not any(m in c for m in sauf)), None)
    col = {"objet": colonne("objet"), "nature": colonne("nature"), "agent": colonne("beneficiaire", "agent", "demandeur"),
           "description": colonne("description", sauf=("objet",)), "etat": colonne("etat", sauf=("livraison",)),
           "livraison": colonne("livraison", sauf=("lieu", "adresse", "date")),
           "saisie": colonne("saisie", "creation", "date de la demande", "date demande", "demande le"), "modif": colonne("modif"),
           "lieu": colonne("lieu", "centre", "caserne")}
    if col["saisie"] is None:
        col["saisie"] = colonne("date", sauf=("modif", "livraison"))
    demandes, vus = [], set()
    for l in lignes[debut:]:
        tout = " ".join(l)
        m = re.search(r"\bDIH\d{6,}", tout)
        if not m or m.group(0) in vus:
            continue
        vus.add(m.group(0))
        case = lambda k: " ".join(l[col[k]].split()) if col[k] is not None and col[k] < len(l) else ""
        atal = re.search(r"\bDF\d{6,}", tout)
        d = {"num": m.group(0), "atal": atal.group(0) if atal else "", "saisie": "", "heure": "", "nature": case("nature"),
             "objet": case("objet"), "agent": case("agent"), "description": case("description"),
             "etat": hab_etat_de(case("etat")), "livraison": hab_livraison_de(case("livraison") or case("etat")), "modif": ""}
        for cle in ("saisie", "modif"):
            date = re.search(r"(\d{2}/\d{2}/\d{4})(?:\s+(\d{1,2}:\d{2}))?", case(cle))
            if date:
                d[cle] = hab_iso(date.group(1))
                if cle == "saisie":
                    d["heure"] = date.group(2) or ""
        if not d["saisie"]:
            date = re.search(r"(\d{2}/\d{2}/\d{4})", tout)
            d["saisie"] = hab_iso(date.group(1)) if date else ""
        if not d["etat"]:
            d["etat"] = hab_etat_de(tout)
        if d["agent"]:   # « Acigne SPV HOMME REDON Clement » -> « REDON Clement » (on enlève le centre et le grade)
            mots = [w for w in d["agent"].split() if hab_sans_accents(w) not in HAB_GRADES]
            centres = {"acigne", hab_sans_accents(case("lieu"))} - {""}
            if mots and hab_sans_accents(mots[0]) in centres:
                mots = mots[1:]
            d["agent"] = " ".join(mots)
        demandes.append(d)
    return demandes


# ---------- les agents : qui a quoi, en quelle taille ----------

def hab_par_article(agents):
    """{(article, taille): {"noms": [agents], "nb": nombre de pièces}}"""
    res = {}
    for a in agents:
        for x in a.get("articles", []):
            if x.get("article"):
                q = int(x.get("qte") or 1)
                case = res.setdefault((x["article"], x.get("taille", "")), {"noms": [], "nb": 0})
                case["noms"].append(a.get("nom", "") + (f" ×{q}" if q > 1 else ""))
                case["nb"] += q
    return res


def hab_demandes_agent(agent, demandes):
    nom = hab_sans_accents(" ".join(agent.get("nom", "").split()))
    return [d for d in demandes if nom and hab_sans_accents(" ".join(d.get("agent", "").split())) == nom]


def hab_lire_agents(lignes):
    """Une liste d'agents dans un tableau Excel. Deux formes acceptées :
    - une ligne par agent et par article (colonnes Agent / Article / Taille / Quantité / Date) ;
    - une ligne par agent, une colonne par article (la case = la taille).
    Renvoie [{nom, grade, articles: [{article, taille, qte, date}]}]."""
    titres, debut = None, 0
    for y, l in enumerate(lignes[:30]):
        bas = [hab_sans_accents(c).strip() for c in l]
        if any(c in ("agent", "nom", "nom prenom", "nom et prenom", "agents", "nom - prenom") or c.startswith("nom") or c.startswith("agent") for c in bas):
            titres, debut = bas, y + 1
            break
    if titres is None:
        return []
    trouve = lambda *mots: next((x for x, c in enumerate(titres) if any(c == m or c.startswith(m) for m in mots)), None)
    c_nom, c_prenom = trouve("agent", "nom"), trouve("prenom")
    if c_prenom == c_nom:
        c_prenom = None
    c_grade, c_article, c_taille = trouve("grade"), trouve("article", "designation", "effet", "equipement"), trouve("taille", "pointure")
    c_qte, c_date, c_notes = trouve("quantite", "qte", "nombre", "nb"), trouve("date", "remis"), trouve("notes", "remarque", "commentaire")
    speciales = {c for c in (c_nom, c_prenom, c_grade, c_article, c_taille, c_qte, c_date, c_notes) if c is not None}
    par_nom = {}
    for l in lignes[debut:]:
        case = lambda c: " ".join(str(l[c]).split()) if c is not None and c < len(l) else ""
        nom = " ".join(x for x in (case(c_nom), case(c_prenom)) if x)
        if not nom or hab_sans_accents(nom) in ("agent", "nom", "total"):
            continue
        a = par_nom.setdefault(hab_sans_accents(nom), {"id": hab_id("g"), "nom": nom, "grade": case(c_grade), "notes": case(c_notes), "articles": []})
        if case(c_grade) and not a["grade"]:
            a["grade"] = case(c_grade)
        if c_article is not None:
            if case(c_article):
                date = hab_lire_date(case(c_date)[:10]) if case(c_date) else None
                a["articles"].append({"article": case(c_article), "taille": case(c_taille), "qte": hab_nombre(case(c_qte) or 1) or 1,
                                      "date": date or ""})
        else:   # une colonne par article
            for x, titre in enumerate(titres):
                if x not in speciales and titre and case(x):
                    a["articles"].append({"article": " ".join(str(lignes[debut - 1][x]).split()), "taille": case(x), "qte": 1, "date": ""})
    return list(par_nom.values())


def hab_fusionner_agents(anciens, nouveaux):
    """Même nom = même agent : ses articles sont remplacés par ceux du fichier (le reste est gardé). Renvoie (liste, ajoutés, mis à jour)."""
    par_nom = {hab_sans_accents(a["nom"]): dict(a) for a in anciens}
    ajout = maj = 0
    for a in nouveaux:
        cle = hab_sans_accents(a["nom"])
        if cle in par_nom:
            ancien = par_nom[cle]
            par_nom[cle] = {**ancien, "grade": a["grade"] or ancien.get("grade", ""), "notes": a["notes"] or ancien.get("notes", ""),
                            "articles": a["articles"] or ancien.get("articles", [])}
            maj += 1
        else:
            par_nom[cle] = a
            ajout += 1
    return sorted(par_nom.values(), key=lambda a: hab_sans_accents(a["nom"])), ajout, maj


def hab_lire_fichier(chemin):
    lignes = hab_lignes_fichier(chemin)
    tableau = hab_lire_tableau(lignes)
    texte = hab_lire_eatal("\n".join("\t".join(l) for l in lignes))
    # un vrai tableau à colonnes (l'export « Editions » d'e-Atal) passe avant le texte de la page enregistrée
    complets = sum(1 for d in tableau if d["etat"] and d["saisie"])
    if tableau and len(tableau) >= 0.8 * len(texte) and complets >= 0.8 * len(tableau):
        return tableau
    return texte


def hab_fusionner_demandes(anciennes, nouvelles):
    """Ajoute les nouvelles demandes et met à jour l'état et la livraison des autres (même n° e-Atal).
    Ce que tu as corrigé à la main (objet, agent, description) est gardé. Renvoie (liste, nb ajoutées, nb mises à jour)."""
    par_num = {d["num"]: dict(d) for d in anciennes}
    ajout = maj = 0
    for d in nouvelles:
        if d["num"] in par_num:
            avant = par_num[d["num"]]
            apres = dict(avant)
            for k, v in d.items():   # l'état et la livraison suivent e-Atal, le reste garde tes corrections
                if v and (k in ("etat", "livraison", "modif", "atal") or not avant.get(k)):
                    apres[k] = v
            if apres != avant:
                maj += 1
            par_num[d["num"]] = apres
        else:
            par_num[d["num"]] = d
            ajout += 1
    return sorted(par_num.values(), key=lambda d: (d.get("saisie", ""), d.get("num", "")), reverse=True), ajout, maj


def hab_lire_dih(texte):
    m = re.search(r"DIH\s*\d{5,}", str(texte or ""), re.I)
    return re.sub(r"\s", "", m.group(0)).upper() if m else ""


def hab_suivre_eatal(hab):
    """Les commandes liées à une demande e-Atal (n° DIH) : livrée sur e-Atal -> réception notée toute seule.
    Renvoie le nombre de commandes réceptionnées ainsi."""
    par_num = {d.get("num"): d for d in hab.get("demandes", [])}
    n = 0
    for c in hab.get("commandes", []):
        d = par_num.get(c.get("dih"))
        reste = int(c.get("qte", 0)) - hab_recu(c)
        if d is None or reste <= 0 or c.get("recu_eatal") or d.get("livraison") != "Livrée":
            continue
        c.setdefault("receptions", []).append({"qte": reste, "date": d.get("modif") or hab_aujourdhui(), "eatal": True})
        c["recu_eatal"] = True
        n += 1
    return n


def hab_etat_eatal(c, demandes):
    d = next((d for d in demandes if c.get("dih") and d.get("num") == c["dih"]), None)
    if d is None:
        return ""
    return d.get("livraison") or d.get("etat") or "Liée"


def hab_demande_en_cours(d):
    return d.get("livraison") in ("En attente", "Partielle", "") and d.get("etat") not in ("Clôturée", "Annulée", "Refusée")


def hab_texte(articles, commandes, aujourdhui=None):
    blocs = []
    for a in articles:
        s = hab_stats(a, commandes, aujourdhui)
        blocs.append(f"{a['nom']} (échéance {hab_fr(s['ech'])}) : {s['rc']}/{s['tot']} reçus\n" + "\n".join(
            f"  {t['taille']} : dotation {t['qte']}, commandé {t['cm']}, reçu {t['rc']}" + (f", reste {t['reste']}" if t["reste"] else "")
            for t in s["t"]))
    return "\n\n".join(blocs)


def hab_id(prefixe):
    return prefixe + format(int(time.time() * 1000), "x") + format(random.randrange(16 ** 4), "04x")


# ---------- l'espace Habillement dans la fenêtre ----------

@methode
def preparer_habillement(self, menu, zone, titre, sous_titre):
    donnees = charger_json(FICHIER_HABILLEMENT, None)
    if not isinstance(donnees, dict) or "articles" not in donnees:
        donnees = json.loads(json.dumps(HAB_DEPART))   # 1er lancement : ta dotation de départ
        ecrire_json(FICHIER_HABILLEMENT, donnees)
    if "agents" not in donnees or "catalogue" not in donnees:   # 3.8 : agents et catalogue d'e-Atal, une seule fois (modifiables ensuite)
        donnees.setdefault("agents", hab_agents_depart())
        donnees.setdefault("catalogue", hab_catalogue_depart())
        ecrire_json(FICHIER_HABILLEMENT, donnees)
    self.hab = {"articles": list(donnees.get("articles", [])), "commandes": list(donnees.get("commandes", [])),
                "demandes": list(donnees.get("demandes", [])), "agents": list(donnees.get("agents", [])),
                "catalogue": list(donnees.get("catalogue", []))}
    self.hab_cat_choisi = None
    self.hab_vue_agents, self.hab_cherche_agent, self.hab_agent_choisi = "agents", "", None
    self.hab_vue_hist, self.hab_cherche = "finies", ""
    self.hab_vue_cmd, self.hab_filtre = "attente", ""
    self.menu_hab = tk.Frame(menu, bg=MENU)   # caché tant qu'on reste dans la Toolbox
    nav = self.nav_hab = Navigation(self.menu_hab, zone, titre, sous_titre)

    def page(nom_icone, nom, aide, constructeur, carte=True):
        cadre = Carte(zone, padx=20, pady=16) if carte else tk.Frame(zone, bg=FOND)
        nav.add(cadre, nom_icone, nom, aide)
        constructeur(cadre)

    nav.groupe("Suivre")
    page("layout-dashboard", "Accueil", "L'habillement de la caserne en un coup d'œil, et ce qu'il y a à faire", self.hab_page_accueil, carte=False)
    page("shirt", "Articles", "Ta dotation collective (ex. surpantalons), par taille, cycle par cycle", self.hab_page_articles, carte=False)
    page("truck", "Commandes", "Ce que tu as commandé, et ce qui est arrivé", self.hab_page_commandes)
    page("users", "Agents", "Chaque agent, ses articles et ses tailles", self.hab_page_agents)
    page("clock", "Historique", "Tes demandes e-Atal passées et en cours, avec leur livraison", self.hab_page_historique)
    nav.groupe("Bilan")
    page("chart-column", "Récap", "Le bilan du cycle en cours, à exporter pour Excel ou copier", self.hab_page_recap)
    self.ligne_version(self.menu_hab).pack(side="bottom", fill="x", padx=(17, 12), pady=(4, 10))
    nav.quand_change = lambda nom: (self.fermer_flottants(), self.hab_rafraichir())
    self.racine.after(3000, self.verifier_echeances_habillement)


@methode
def menu_modes(self, _evt=None):
    m = tk.Menu(self.racine, tearoff=0, bg=CARTE, fg=TEXTE, activebackground=ACCENT, activeforeground=FOND)
    for mode, nom in (("toolbox", "Crz Toolbox"), ("habillement", "Crz Habillement")):
        m.add_command(label=("✓  " if self.mode == mode else "     ") + nom, command=lambda x=mode: self.changer_mode(x))
    m.tk_popup(self.logo.winfo_rootx() + 30, self.logo.winfo_rooty() + self.logo.winfo_height() + 4)


@methode
def changer_mode(self, mode, ouvrir=True):
    """Passe de la Toolbox à l'Habillement (ou l'inverse) : on échange le menu de gauche et la page affichée."""
    if mode == self.mode:
        return
    avant, apres = (self.navigation, self.nav_hab) if mode == "habillement" else (self.nav_hab, self.navigation)
    menu_avant, menu_apres = (self.menu_toolbox, self.menu_hab) if mode == "habillement" else (self.menu_hab, self.menu_toolbox)
    for cadre, *_ in avant.pages:
        cadre.pack_forget()
    menu_avant.pack_forget()
    menu_apres.pack(fill="both", expand=True)
    self.mode = mode
    nom = "Habillement" if mode == "habillement" else "Toolbox"
    self.logo.itemconfig(self.logo_nom, text=nom)
    x = self.logo.coords(self.logo_nom)[0] + tk.font.Font(font=police(13)).measure(nom) + 8
    self.logo.coords(self.logo_fleche, x, 15)
    if ouvrir:
        noms = [p[1] for p in apres.pages]
        apres.select(noms.index(apres.actuelle) if apres.actuelle in noms else noms.index("Accueil"))
    self.fermer_flottants()


@methode
def aller_hab(self, nom):
    if self.mode != "habillement":
        self.changer_mode("habillement", ouvrir=False)
    noms = [p[1] for p in self.nav_hab.pages]
    self.nav_hab.select(noms.index(nom) if nom in noms else 0)


@methode
def hab_sauver(self):
    hab_suivre_eatal(self.hab)
    hab_remettre_aux_agents(self.hab)
    ecrire_json(FICHIER_HABILLEMENT, self.hab)
    self.hab_rafraichir()
    self.verifier_echeances_habillement(planifier=False)


@methode
def hab_rafraichir(self):
    """Redessine la page Habillement affichée (et le compteur du menu)."""
    attente = sum(1 for c in self.hab["commandes"] if hab_recu(c) < int(c.get("qte", 0)))
    self.nav_hab.compter("Commandes", attente, ROSE)
    if self.mode != "habillement":
        return
    {"Accueil": self.hab_maj_accueil, "Articles": self.hab_maj_articles,
     "Commandes": self.hab_maj_commandes, "Historique": self.hab_maj_historique, "Agents": self.hab_maj_agents, "Récap": self.hab_maj_recap}.get(self.nav_hab.actuelle, lambda: None)()


@methode
def verifier_echeances_habillement(self, planifier=True):
    """Bonus : les échéances dépassées ou proches apparaissent aussi dans le « À faire » de la Toolbox."""
    try:
        g = hab_global(self.hab["articles"], self.hab["commandes"])
        retard = [(a, s) for a, s in g["tous"] if not s["fini"] and s["j"] < 0]
        proches = [(a, s) for a, s in g["tous"] if not s["fini"] and 0 <= s["j"] <= HAB_JOURS_BIENTOT]
        voir = lambda: self.aller_hab("Accueil")
        if retard:
            a, s = min(retard, key=lambda x: x[1]["j"])
            autres = f" (+{len(retard) - 1})" if len(retard) > 1 else ""
            self.tache("habillement", "attention", f"Habillement : {a['nom']} en retard de {-s['j']} j{autres}",
                       f"Échéance du {hab_fr(s['ech'])}, {s['rc']}/{s['tot']} pièces reçues.", "Voir", voir, prevenir=False)
        elif proches:
            a, s = min(proches, key=lambda x: x[1]["j"])
            autres = f" (+{len(proches) - 1})" if len(proches) > 1 else ""
            self.tache("habillement", "info", f"Habillement : {a['nom']}, échéance dans {s['j']} j{autres}",
                       f"Le {hab_fr(s['ech'])}, {s['rc']}/{s['tot']} pièces reçues.", "Voir", voir)
        else:
            self.tache_finie("habillement")
    finally:
        if planifier:   # on revérifie toutes les 6 heures (les jours passent même si rien ne change)
            self.racine.after(6 * 3600 * 1000, self.verifier_echeances_habillement)


# ---------- Accueil ----------

@methode
def hab_page_accueil(self, cadre):
    ligne1 = tk.Frame(cadre, bg=FOND)
    ligne1.pack(fill="x")
    self.hab_tuiles = {}
    for col, (cle, titre, couleur, aide) in enumerate((
            ("recues", "Pièces reçues", CYAN, "Les pièces arrivées sur le cycle en cours, sur toute la dotation."),
            ("livraison", "En livraison", ROSE, "Commandées, pas encore reçues."),
            ("commander", "À commander", TEXTE, "Les pièces de la dotation pas encore commandées sur ce cycle."),
            ("echeance", "Prochaine échéance", TEXTE, "Le prochain renouvellement d'un article pas encore complet."))):
        ligne1.columnconfigure(col, weight=1, uniform="tuile")
        carte, self.hab_tuiles[cle] = self.tuile(ligne1, titre, couleur)
        carte.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 5, 0 if col == 3 else 5))
        Bulle(carte, aide)

    ligne2 = tk.Frame(cadre, bg=FOND)
    ligne2.pack(fill="x", pady=(12, 0))
    ligne2.columnconfigure(0, weight=1)
    ligne2.columnconfigure(1, minsize=344)
    a_faire = Carte(ligne2, padx=16, pady=12)
    a_faire.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
    tete = tk.Frame(a_faire, bg=CARTE)
    tete.pack(fill="x")
    petit_titre(tete, "À faire").pack(side="left")
    self.hab_compteur = tk.Label(tete, text="", bg=CARTE, fg=ETEINT, font=police(9))
    self.hab_compteur.pack(side="right")
    self.hab_cadre_a_faire = tk.Frame(a_faire, bg=CARTE)
    self.hab_cadre_a_faire.pack(fill="both", expand=True, pady=(4, 0))

    droite = tk.Frame(ligne2, bg=FOND)
    droite.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
    actions = Carte(droite, padx=13, pady=12)
    actions.pack(fill="x")
    petit_titre(actions, "Actions rapides").pack(fill="x", padx=3, pady=(0, 4))
    grille = tk.Frame(actions, bg=CARTE)
    grille.pack(fill="x")
    self.hab_infos = {}
    for i, (cle, nom_ic, titre, commande) in enumerate((
            ("commande", "clipboard", "Commande", lambda: self.hab_form_commande()),
            ("reception", "package", "Réception", lambda: self.hab_aller_commandes("attente")),
            ("article", "shirt", "Article", lambda: self.hab_form_article()),
            ("recap", "download", "Récap", lambda: self.aller_hab("Récap")))):
        grille.columnconfigure(i % 2, weight=1, uniform="a")
        self.hab_infos[cle] = self.action_rapide(grille, nom_ic, titre, CYAN, commande, i // 2, i % 2)
    self.hab_infos["commande"].config(text="Nouvelle")
    self.hab_infos["article"].config(text="Ajouter")
    self.hab_infos["recap"].config(text="Pour Excel")

    livraisons = Carte(cadre, padx=16, pady=12)
    livraisons.pack(fill="x", pady=(12, 0))
    tete = tk.Frame(livraisons, bg=CARTE)
    tete.pack(fill="x")
    petit_titre(tete, "Livraisons attendues").pack(side="left")
    lien = tk.Label(tete, text="Tout voir ›", bg=CARTE, fg=CYAN, font=police(9), cursor="hand2")
    lien.pack(side="right")
    lien.bind("<Button-1>", lambda e: self.hab_aller_commandes("attente"))
    self.hab_cadre_livraisons = tk.Frame(livraisons, bg=CARTE)
    self.hab_cadre_livraisons.pack(fill="x", pady=(6, 0))
    self.hab_maj_accueil()


@methode
def hab_maj_accueil(self):
    g = hab_global(self.hab["articles"], self.hab["commandes"])
    tot = g["tot"] or 1
    complet = g["tot"] and g["rc"] >= g["tot"]
    self.remplir_tuile(self.hab_tuiles["recues"], str(g["rc"]), f"/ {g['tot']}", "Sur le cycle en cours", g["rc"] / tot,
                       "Complet" if complet else f"{round(100 * g['rc'] / tot)} %", VERT if complet else ETEINT)
    self.remplir_tuile(self.hab_tuiles["livraison"], str(g["att"]), "pièce" if g["att"] < 2 else "pièces", "Commandées, pas encore reçues",
                       g["att"] / tot, "", GRIS)
    self.remplir_tuile(self.hab_tuiles["commander"], str(g["acmd"]), "pièce" if g["acmd"] < 2 else "pièces", "Pas encore commandées",
                       g["acmd"] / tot, "", GRIS, couleur_jauge=VIOLET)
    p = g["prochain"]
    if p:
        a, s = p
        a_attendre = max(s["j"], 0) / max(1, int(a["periodeMois"]) * 30.44)
        self.remplir_tuile(self.hab_tuiles["echeance"], str(abs(s["j"])), "jours de retard" if s["j"] < 0 else "jours",
                           f"{a['nom']} · {hab_fr(s['ech'])}", a_attendre, s["etat"], s["couleur"], couleur_jauge=s["couleur"])
    else:
        self.remplir_tuile(self.hab_tuiles["echeance"], "0", "en attente", "Tout est renouvelé", 0, "Calme", VERT)
    self.hab_infos["reception"].config(text=f"{g['att']} en attente", fg=ROSE if g["att"] else ETEINT)

    vider(self.hab_cadre_a_faire)
    points = hab_a_faire(g, self.hab.get("demandes", []))
    self.hab_compteur.config(text=hab_pluriel(len(points), "point") if points else "Rien", fg=ETEINT)
    if not points:
        libelle(self.hab_cadre_a_faire, "Rien à faire", 13, VERT).pack(fill="x", pady=(12, 4))
        libelle(self.hab_cadre_a_faire, "Tout est commandé et à l'heure. Les échéances proches et les livraisons "
                                        "attendues s'afficheront ici.", 9, GRIS, largeur=520).pack(fill="x")
    for niveau, texte, bouton, (quoi, *arg) in points:
        action = {"articles": lambda: self.aller_hab("Articles"),
                  "commandes": lambda: self.hab_aller_commandes("attente"),
                  "historique": lambda: self.hab_aller_commandes("eatal"),
                  "reste": lambda i=(arg[0] if arg else None): self.hab_form_reste(i)}[quoi]
        ligne_etat(self.hab_cadre_a_faire, niveau, texte, "", bouton, action)

    vider(self.hab_cadre_livraisons)
    noms = {a["id"]: a["nom"] for a in self.hab["articles"]}
    attendues = sorted((c for c in self.hab["commandes"] if hab_recu(c) < int(c.get("qte", 0))), key=lambda c: c.get("date", ""))
    if not attendues:
        libelle(self.hab_cadre_livraisons, "Aucune livraison attendue.", 10, GRIS).pack(fill="x", pady=(2, 2))
    for c in attendues[:5]:
        l = tk.Frame(self.hab_cadre_livraisons, bg=CARTE)
        l.pack(fill="x", pady=2)
        reste = int(c["qte"]) - hab_recu(c)
        libelle(l, f"{hab_nom_commande(c, noms)} · {c['taille']}" + (f" · {c['agent']}" if c.get("agent") else ""), 10, TEXTE).pack(side="left")
        libelle(l, f"  commandé le {hab_fr(c['date'])}" + (f" · bon {c['bon']}" if c.get("bon") else ""), 9, ETEINT).pack(side="left")
        libelle(l, f"{reste} / {c['qte']} attendue{'s' if reste > 1 else ''}", 10, ROSE).pack(side="right")
    if len(attendues) > 5:
        libelle(self.hab_cadre_livraisons, f"+ {len(attendues) - 5} autre{'s' if len(attendues) > 6 else ''}", 9, ETEINT).pack(fill="x", pady=(2, 0))


# ---------- Articles ----------

def zone_defilante(parent, fond=FOND):
    """Un cadre qu'on peut faire défiler à la molette. Renvoie le cadre intérieur à remplir."""
    toile = tk.Canvas(parent, bg=fond, highlightthickness=0)
    defile = ttk.Scrollbar(parent, orient="vertical", command=toile.yview)
    toile.configure(yscrollcommand=defile.set)
    defile.pack(side="right", fill="y")
    toile.pack(side="left", fill="both", expand=True)
    dedans = tk.Frame(toile, bg=fond)
    fen = toile.create_window(0, 0, window=dedans, anchor="nw")
    toile.bind("<Configure>", lambda e: toile.itemconfigure(fen, width=e.width), add="+")
    dedans.bind("<Configure>", lambda e: toile.configure(scrollregion=toile.bbox("all")))
    toile.bind("<Enter>", lambda e: toile.bind_all("<MouseWheel>", lambda ev: toile.yview_scroll(-ev.delta // 120, "units")))
    toile.bind("<Leave>", lambda e: toile.unbind_all("<MouseWheel>"))
    return dedans


@methode
def hab_page_articles(self, cadre):
    haut = tk.Frame(cadre, bg=FOND)
    haut.pack(fill="x", pady=(0, 10))
    Bouton(haut, "Ajouter un article", lambda: self.hab_form_article(), "principal", petit=True).pack(side="left")
    Bouton(haut, "Exporter pour Excel", self.hab_exporter, petit=True).pack(side="right")
    self.hab_liste_articles = zone_defilante(cadre)
    self.hab_maj_articles()


@methode
def hab_maj_articles(self):
    vider(self.hab_liste_articles)
    articles = sorted(self.hab["articles"], key=lambda a: hab_ajouter_mois(a["debutCycle"], a["periodeMois"]))
    if not articles:
        c = Carte(self.hab_liste_articles, padx=20, pady=24)
        c.pack(fill="x")
        libelle(c, "Aucun article pour l'instant. Ajoute ton premier article (surpantalon, veste...).", 10, GRIS).pack()
        return
    for a in articles:
        s = hab_stats(a, self.hab["commandes"])
        c = Carte(self.hab_liste_articles, padx=18, pady=14)
        c.pack(fill="x", pady=(0, 10))
        tete = tk.Frame(c, bg=CARTE)
        tete.pack(fill="x")
        libelle(tete, a["nom"], 12, TEXTE, True).pack(side="left")
        libelle(tete, s["etat"], 10, s["couleur"]).pack(side="right")
        chiffre = tk.Frame(c, bg=CARTE)
        chiffre.pack(fill="x", pady=(4, 0))
        tk.Label(chiffre, text=str(s["rc"]), bg=CARTE, fg=CYAN, font=police(22)).pack(side="left")
        tk.Label(chiffre, text=f"/ {s['tot']} reçus", bg=CARTE, fg=GRIS, font=police(11)).pack(side="left", anchor="s", pady=(0, 6), padx=(4, 0))
        restant = f"{-s['j']} j de retard" if s["j"] < 0 else f"{s['j']} j restants"
        libelle(c, f"Tous les {a['periodeMois']} mois · du {hab_fr(a['debutCycle'])} au {hab_fr(s['ech'])} · {restant}",
                9, ETEINT).pack(fill="x")
        barre = Jauge(c, CYAN)
        barre.pack(fill="x", pady=(8, 8))
        barre.regler(s["rc"] / (s["tot"] or 1), CYAN)
        table = tk.Frame(c, bg=CARTE)
        table.pack(fill="x")
        for col, (titre, droite) in enumerate((("Taille", False), ("Dotation", True), ("Commandé", True), ("Reçu", True), ("Reste", True))):
            table.columnconfigure(col, weight=1, uniform="t")
            libelle(table, titre, 9, ETEINT).grid(row=0, column=col, sticky="e" if droite else "w", pady=(0, 4))
        for r, t in enumerate(s["t"], start=1):
            valeurs = (t["taille"], t["qte"], t["cm"], t["rc"], t["reste"])
            for col, v in enumerate(valeurs):
                couleur = (VERT if not t["reste"] else TEXTE) if col == 4 else (TEXTE if col == 0 else GRIS)
                libelle(table, str(v), 10, couleur, col == 0).grid(row=r, column=col, sticky="w" if col == 0 else "e", pady=1)
        boutons = tk.Frame(c, bg=CARTE)
        boutons.pack(fill="x", pady=(10, 0))
        if s["acmd"]:
            Bouton(boutons, "Commander le reste", lambda i=a["id"]: self.hab_form_reste(i), "principal", petit=True).pack(side="left", padx=(0, 8))
        Bouton(boutons, "Nouvelle commande", lambda i=a["id"]: self.hab_form_commande(article=i), petit=True).pack(side="left", padx=(0, 8))
        Bouton(boutons, "Nouveau cycle", lambda x=a: self.hab_nouveau_cycle(x), petit=True).pack(side="left", padx=(0, 8))
        Bouton(boutons, "Modifier", lambda x=a: self.hab_form_article(x), petit=True).pack(side="left")


@methode
def hab_nouveau_cycle(self, a):
    if messagebox.askyesno("Nouveau cycle", f"Démarrer un nouveau cycle pour « {a['nom']} » à partir d'aujourd'hui ?\n\n"
                                            "Les compteurs repartent à zéro, l'historique des commandes est gardé.", parent=self.racine):
        a["debutCycle"] = hab_aujourdhui()
        self.hab_sauver()
        self.toast("Nouveau cycle démarré")


# ---------- Commandes ----------

@methode
def hab_page_commandes(self, cadre):
    haut = tk.Frame(cadre, bg=CARTE)
    haut.pack(fill="x")
    self.hab_btn_vues = {}
    for cle in ("attente", "recu", "eatal"):
        b = tk.Label(haut, text="", bg=CARTE, fg=GRIS, font=police(10), padx=12, pady=6, cursor="hand2")
        b.pack(side="left", padx=(0, 4))
        b.bind("<Button-1>", lambda e, k=cle: self.hab_aller_commandes(k))
        self.hab_btn_vues[cle] = b
    Bouton(haut, "Nouvelle commande", lambda: self.hab_form_commande(), "principal", petit=True).pack(side="right")
    self.hab_choix_filtre = ttk.Combobox(haut, state="readonly", width=24, font=police(10))
    self.hab_choix_filtre.pack(side="right", padx=8)
    self.hab_choix_filtre.bind("<<ComboboxSelected>>", lambda e: self.hab_changer_filtre())
    self.hab_aide_cmd = libelle(cadre, "", 9, GRIS, largeur=860)
    self.hab_aide_cmd.pack(fill="x", pady=(8, 6))
    liste = tk.Frame(cadre, bg=CARTE)
    liste.pack(fill="both", expand=True)
    self.hab_table_cmd = ttk.Treeview(liste, show="headings", height=12, selectmode="browse")
    self.hab_table_cmd.tag_configure("partiel", foreground=ORANGE)
    self.hab_table_cmd.tag_configure("complet", foreground=VERT)
    defile = ttk.Scrollbar(liste, orient="vertical", command=self.hab_table_cmd.yview)
    self.hab_table_cmd.configure(yscrollcommand=defile.set)
    defile.pack(side="right", fill="y")
    self.hab_table_cmd.pack(side="left", fill="both", expand=True)
    self.hab_table_cmd.bind("<Double-1>", lambda e: self.hab_modifier_commande() if self.hab_vue_cmd == "eatal" else self.hab_receptionner())
    bas = tk.Frame(cadre, bg=CARTE)
    bas.pack(fill="x", pady=(10, 0))
    self.hab_btn_recep = Bouton(bas, "Réceptionner", self.hab_receptionner, "principal", petit=True)
    self.hab_btn_recep.pack(side="left", padx=(0, 8))
    Bouton(bas, "Modifier", self.hab_modifier_commande, petit=True).pack(side="left", padx=(0, 8))
    Bouton(bas, "Supprimer", self.hab_supprimer_commande, petit=True).pack(side="left", padx=(0, 8))
    Bouton(bas, "Exporter pour Excel", self.hab_exporter, petit=True).pack(side="left")
    Bouton(bas, "Copier pour le magasin", self.hab_copier_relance, petit=True).pack(side="left", padx=(8, 0))
    self.hab_btn_lier = Bouton(bas, "Faire la commande", self.hab_commander_demande, "principal", petit=True)
    self.hab_btn_import_cmd = Bouton(bas, "Importer d'e-Atal", self.hab_form_import, petit=True)
    self.hab_pied_cmd = libelle(bas, "", 9, ETEINT)
    self.hab_pied_cmd.pack(side="right")
    self.hab_maj_commandes()


@methode
def hab_aller_commandes(self, vue):
    self.hab_vue_cmd = vue
    if self.mode == "habillement" and self.nav_hab.actuelle == "Commandes":
        self.hab_maj_commandes()
    else:
        self.aller_hab("Commandes")


@methode
def hab_changer_filtre(self):
    choix = self.hab_choix_filtre.get()
    self.hab_filtre = next((a["id"] for a in self.hab["articles"] if a["nom"] == choix), "")
    if choix in ("Dotation collective", "Pour les agents"):
        self.hab_filtre = choix
    self.hab_maj_commandes()


@methode
def hab_maj_commandes(self):
    noms = {a["id"]: a["nom"] for a in self.hab["articles"]}
    self.hab_choix_filtre["values"] = ["Tous les articles", "Dotation collective", "Pour les agents"] + [a["nom"] for a in self.hab["articles"]]
    self.hab_choix_filtre.set(self.hab_filtre if self.hab_filtre in ("Dotation collective", "Pour les agents") else noms.get(self.hab_filtre, "Tous les articles"))
    commandes = sorted(self.hab["commandes"], key=lambda c: c.get("date", ""), reverse=True)
    if self.hab_filtre == "Dotation collective":
        commandes = [c for c in commandes if not c.get("agent")]
    elif self.hab_filtre == "Pour les agents":
        commandes = [c for c in commandes if c.get("agent")]
    elif self.hab_filtre:
        commandes = [c for c in commandes if c.get("articleId") == self.hab_filtre]
    attente = [c for c in commandes if hab_recu(c) < int(c.get("qte", 0))]
    recues = [c for c in commandes if hab_recu(c) >= int(c.get("qte", 0))]
    dem_cours = [d for d in self.hab.get("demandes", []) if hab_demande_en_cours(d)]
    for cle, (texte, n) in {"attente": ("En attente", len(attente)), "recu": ("Reçues", len(recues)),
                            "eatal": ("Demandes e-Atal en cours", len(dem_cours))}.items():
        actif = cle == self.hab_vue_cmd
        self.hab_btn_vues[cle].config(text=f"{texte} · {n}", bg=SURFACE if actif else CARTE, fg=ACCENT if actif else GRIS)
    t = self.hab_table_cmd
    t.delete(*t.get_children())
    eatal = self.hab_vue_cmd == "eatal"
    for b in (self.hab_btn_lier, self.hab_btn_import_cmd):
        b.pack(side="left", padx=(8, 0)) if eatal else b.pack_forget()
    if eatal:
        self.hab_aide_cmd.config(text="Tes demandes e-Atal pas encore livrées. « Faire la commande » crée la commande liée à son n° DIH : "
                                      "quand e-Atal la dira livrée (au prochain import), elle sera réceptionnée toute seule.")
        self.hab_colonnes(t, (("num", "N° e-Atal", 100, "w"), ("saisie", "Saisie le", 80, "w"), ("objet", "Objet", 130, "w"),
                              ("agent", "Agent", 130, "w"), ("article", "Article", 150, "w"), ("etat", "État", 100, "w"),
                              ("livr", "Livraison", 80, "w"), ("cmd", "Commande", 70, "w")))
        liees = {c.get("dih") for c in self.hab["commandes"] if c.get("dih")}
        for d in dem_cours:
            t.insert("", "end", iid="dem:" + d["num"], tags=("partiel",),
                     values=(d["num"], hab_fr(d.get("saisie")), d.get("objet", ""), d.get("agent", ""),
                             " · ".join(v for v in (d.get("article", ""), d.get("taille", "")) if v), d.get("etat", ""),
                             d.get("livraison", ""), "Faite" if d["num"] in liees else "À faire"))
        if dem_cours:
            t.selection_set("dem:" + dem_cours[0]["num"])
        self.hab_pied_cmd.config(text=f"{hab_pluriel(len(dem_cours), 'demande')} en cours" if dem_cours else "Aucune demande e-Atal en cours")
        self.hab_btn_recep.pack_forget()
        return
    self.hab_aide_cmd.config(text="Une ligne par taille commandée. « Réceptionner » note une livraison, même partielle (double-clic aussi).")
    self.hab_colonnes(t, (("article", "Article", 200, "w"), ("pour", "Pour", 140, "w"), ("taille", "Taille", 70, "w"), ("qte", "Qté", 50, "e"),
                          ("date", "Commandé le", 96, "w"), ("bon", "N° bon / DIH", 110, "w"), ("recu", "Reçu", 56, "e"),
                          ("eatal", "e-Atal", 90, "w"), ("notes", "Notes", 110, "w")))
    lignes = attente if self.hab_vue_cmd == "attente" else recues
    for c in lignes:
        r, q = hab_recu(c), int(c.get("qte", 0))
        t.insert("", "end", iid=c["id"], tags=("complet" if r >= q else "partiel" if r else ""),
                 values=(hab_nom_commande(c, noms), c.get("agent") or "Collectif", c.get("taille", ""), q, hab_fr(c.get("date")),
                         c.get("bon") or c.get("dih", ""), f"{r} / {q}", hab_etat_eatal(c, self.hab.get("demandes", [])), c.get("notes", "")))
    if lignes:
        t.selection_set(lignes[0]["id"])
    pieces = sum(int(c.get("qte", 0)) for c in lignes)
    vide = "Aucune commande en attente" if self.hab_vue_cmd == "attente" else "Aucune commande reçue pour l'instant"
    self.hab_pied_cmd.config(text=f"{hab_pluriel(len(lignes), 'commande')}, {hab_pluriel(pieces, 'pièce')}" if lignes else vide)
    (self.hab_btn_recep.pack if self.hab_vue_cmd == "attente" else self.hab_btn_recep.pack_forget)(
        **({"side": "left", "padx": (0, 8), "before": self.hab_btn_recep.master.winfo_children()[1]} if self.hab_vue_cmd == "attente" else {}))


@methode
def hab_commande_choisie(self):
    choix = self.hab_table_cmd.selection()
    c = next((c for c in self.hab["commandes"] if choix and c["id"] == choix[0]), None)
    if c is None:
        self.toast("Choisis d'abord une commande dans la liste", "attention")
    return c


@methode
def hab_demande_cmd(self):
    choix = self.hab_table_cmd.selection()
    num = choix[0][4:] if choix and choix[0].startswith("dem:") else ""
    return next((d for d in self.hab.get("demandes", []) if num and d["num"] == num), None)


@methode
def hab_commander_demande(self):
    """Crée la commande liée à la demande e-Atal choisie (n° DIH et agent déjà remplis)."""
    d = self.hab_demande_cmd()
    if d is None:
        return self.toast("Choisis une demande dans la liste", "attention")
    agent = next((a["nom"] for a in self.hab.get("agents", []) if d.get("agent") and hab_sans_accents(a["nom"]) == hab_sans_accents(d["agent"])), None)
    res = self.hab_form_commande(agent=agent)
    if res:
        self.hab_choix_dih.set(next((x for x in self.hab_choix_dih["values"] if x.startswith(d["num"])), d["num"]))
        art, taille, notes = res[1], res[2], res[6]
        if agent and d.get("article"):
            art.set(d["article"])
            art.event_generate("<<ComboboxSelected>>")
            taille.set(d.get("taille", ""))
        if d.get("description") and not notes.get():
            notes.insert(0, d["description"])
    return res


@methode
def hab_receptionner(self):
    c = self.hab_commande_choisie()
    if c and hab_recu(c) < int(c["qte"]):
        self.hab_form_reception(c)


@methode
def hab_modifier_commande(self):
    if self.hab_vue_cmd == "eatal":
        d = self.hab_demande_cmd()
        return d and self.hab_modifier_demande(d)
    c = self.hab_commande_choisie()
    if c:
        self.hab_form_commande(c)


@methode
def hab_supprimer_commande(self):
    if self.hab_vue_cmd == "eatal":
        d = self.hab_demande_cmd()
        return d and self.hab_supprimer_demande(d)
    c = self.hab_commande_choisie()
    if c and messagebox.askyesno("Supprimer", "Supprimer cette commande ?", parent=self.racine):
        self.hab["commandes"] = [x for x in self.hab["commandes"] if x["id"] != c["id"]]
        self.hab_sauver()
        self.toast("Commande supprimée")


# ---------- Récap ----------

# ---------- Agents ----------

@methode
def hab_page_agents(self, cadre):
    haut = tk.Frame(cadre, bg=CARTE)
    haut.pack(fill="x")
    self.hab_btn_agents = {}
    for cle in ("agents", "articles", "catalogue"):
        b = tk.Label(haut, text="", bg=CARTE, fg=GRIS, font=police(10), padx=12, pady=6, cursor="hand2")
        b.pack(side="left", padx=(0, 4))
        b.bind("<Button-1>", lambda e, k=cle: (setattr(self, "hab_vue_agents", k), self.hab_maj_agents()))
        self.hab_btn_agents[cle] = b
    self.hab_btn_ajouter = Bouton(haut, "Ajouter un agent", lambda: self.hab_form_catalogue() if self.hab_vue_agents == "catalogue" else self.hab_form_agent(),
                                  "principal", petit=True)
    self.hab_btn_ajouter.pack(side="right")
    Bouton(haut, "Importer une liste", self.hab_importer_agents, petit=True).pack(side="right", padx=8)
    self.hab_champ_agent = champ(haut, 18)
    self.hab_champ_agent.pack(side="right", padx=(0, 4), ipady=3)
    self.hab_champ_agent.bind("<KeyRelease>", lambda e: (setattr(self, "hab_cherche_agent", self.hab_champ_agent.get().strip()), self.hab_maj_agents()))
    libelle(haut, "Chercher", 9, GRIS).pack(side="right", padx=(0, 6))
    corps = tk.Frame(cadre, bg=CARTE)
    corps.pack(fill="both", expand=True, pady=(10, 0))
    # à gauche : la liste ; à droite : la fiche de l'agent choisi
    self.hab_fiche = tk.Frame(corps, bg=SURFACE, width=340, padx=14, pady=12)   # placée d'abord : la liste ne l'écrase jamais
    self.hab_fiche.pack(side="right", fill="y", padx=(12, 0))
    self.hab_fiche.pack_propagate(False)
    gauche = tk.Frame(corps, bg=CARTE)
    gauche.pack(side="left", fill="both", expand=True)
    self.hab_table_agents = ttk.Treeview(gauche, show="headings", height=16, selectmode="browse")
    defile = ttk.Scrollbar(gauche, orient="vertical", command=self.hab_table_agents.yview)
    self.hab_table_agents.configure(yscrollcommand=defile.set)
    defile.pack(side="right", fill="y")
    self.hab_table_agents.pack(side="left", fill="both", expand=True)
    self.hab_table_agents.bind("<<TreeviewSelect>>", lambda e: self.hab_agent_selectionne())
    self.hab_table_agents.bind("<Double-1>", lambda e: self.hab_form_catalogue(self.hab_cat_choisi) if self.hab_vue_agents == "catalogue" and self.hab_cat_choisi
                               else self.hab_agent_choisi and self.hab_form_agent(self.hab_agent_choisi))
    bas = tk.Frame(cadre, bg=CARTE)
    bas.pack(fill="x", pady=(10, 0))
    Bouton(bas, "Exporter pour Excel", self.hab_exporter, petit=True).pack(side="left")
    self.hab_pied_agents = libelle(bas, "", 9, ETEINT)
    self.hab_pied_agents.pack(side="right")
    self.hab_maj_agents()


@methode
def hab_maj_agents(self):
    agents = self.hab.get("agents", [])
    par_article = hab_par_article(agents)
    for cle, nom, n in (("agents", "Par agent", len(agents)), ("articles", "Par article", len({k[0] for k in par_article})),
                        ("catalogue", "Catalogue", len(self.hab.get("catalogue", [])))):
        actif = cle == self.hab_vue_agents
        self.hab_btn_agents[cle].config(text=f"{nom} · {n}", bg=SURFACE if actif else CARTE, fg=ACCENT if actif else GRIS)
    self.hab_btn_ajouter.config(text="Ajouter un article" if self.hab_vue_agents == "catalogue" else "Ajouter un agent")
    t = self.hab_table_agents
    t.delete(*t.get_children())
    cherche = hab_sans_accents(self.hab_cherche_agent)
    if self.hab_vue_agents == "agents":
        colonnes = (("nom", "Agent", 170, "w"), ("grade", "Grade", 70, "w"), ("nb", "Articles", 70, "e"), ("dem", "Demandes", 80, "e"))
        self.hab_colonnes(t, colonnes)
        for a in agents:
            texte = hab_sans_accents(" ".join([a.get("nom", ""), a.get("grade", "")] + [f"{x.get('article', '')} {x.get('taille', '')}" for x in a.get("articles", [])]))
            if cherche and cherche not in texte:
                continue
            dem = hab_demandes_agent(a, self.hab.get("demandes", []))
            t.insert("", "end", iid=a["id"], values=(a["nom"], a.get("grade", ""), sum(int(x.get("qte") or 1) for x in a.get("articles", [])),
                                                    f"{sum(1 for d in dem if hab_demande_en_cours(d))} en cours" if dem else ""))
        if self.hab_agent_choisi and t.exists(self.hab_agent_choisi["id"]):
            t.selection_set(self.hab_agent_choisi["id"])
    elif self.hab_vue_agents == "catalogue":
        colonnes = (("code", "Code", 110, "w"), ("article", "Article", 200, "w"), ("dot", "Dotation", 64, "e"), ("tailles", "Tailles", 160, "w"))
        self.hab_colonnes(t, colonnes)
        for c in self.hab.get("catalogue", []):
            if cherche and cherche not in hab_sans_accents(f"{c.get('code', '')} {c['nom']} {' '.join(c.get('tailles', []))}"):
                continue
            init, maxi = c.get("init", ""), c.get("max", "")
            t.insert("", "end", iid=c["id"], values=(c.get("code", ""), c["nom"], f"{init}" if init == maxi else f"{init} à {maxi}", " ".join(c.get("tailles", []))))
        if self.hab_cat_choisi and t.exists(self.hab_cat_choisi["id"]):
            t.selection_set(self.hab_cat_choisi["id"])
    else:
        colonnes = (("article", "Article", 170, "w"), ("taille", "Taille", 70, "w"), ("nb", "Pièces", 70, "e"), ("qui", "Agents", 260, "w"))
        self.hab_colonnes(t, colonnes)
        for (article, taille), c in sorted(par_article.items(), key=lambda k: (hab_sans_accents(k[0][0]), k[0][1])):
            if cherche and cherche not in hab_sans_accents(f"{article} {taille} {' '.join(c['noms'])}"):
                continue
            t.insert("", "end", values=(article, taille, c["nb"], ", ".join(c["noms"])))
    self.hab_dessiner_fiche()
    n_art = sum(len(a.get("articles", [])) for a in agents)
    self.hab_pied_agents.config(text=f"{hab_pluriel(len(agents), 'agent')} · {hab_pluriel(n_art, 'article')} attribué{'s' if n_art > 1 else ''}")


@methode
def hab_colonnes(self, t, colonnes):
    t.configure(columns=[c[0] for c in colonnes])
    for cle, titre, larg, ancre in colonnes:
        t.heading(cle, text=titre, anchor=ancre)
        t.column(cle, width=larg, anchor=ancre, stretch=cle in ("nom", "qui", "article"))


@methode
def hab_agent_selectionne(self):
    choix = self.hab_table_agents.selection()
    if self.hab_vue_agents == "catalogue":
        self.hab_cat_choisi = next((c for c in self.hab.get("catalogue", []) if choix and c["id"] == choix[0]), None)
        return self.hab_dessiner_fiche()
    if self.hab_vue_agents != "agents":
        return
    self.hab_agent_choisi = next((a for a in self.hab.get("agents", []) if choix and a["id"] == choix[0]), None)
    self.hab_dessiner_fiche()


@methode
def hab_dessiner_fiche(self):
    f = self.hab_fiche
    vider(f)
    if self.hab_vue_agents == "catalogue" and self.hab_cat_choisi in self.hab.get("catalogue", []):
        return self.hab_fiche_catalogue(f, self.hab_cat_choisi)
    a = self.hab_agent_choisi if self.hab_vue_agents == "agents" else None
    if a is None or a not in self.hab.get("agents", []):
        self.hab_agent_choisi = None
        texte = ("Choisis un agent dans la liste pour voir ses articles." if self.hab.get("agents")
                 else "Aucun agent pour l'instant. Importe ta liste (Excel) ou ajoute-les un par un.")
        if self.hab_vue_agents == "articles":
            texte = "Chaque ligne : un article dans une taille, et les agents qui l'ont."
        elif self.hab_vue_agents == "catalogue":
            texte = ("Les articles de la dotation et leurs tailles, proposés quand tu notes les articles d'un agent. "
                     "Choisis-en un pour le modifier ou le retirer, ou ajoute-en un.")
        libelle(f, texte, 10, GRIS, fond=SURFACE, largeur=300).pack(fill="x")
        return
    libelle(f, a["nom"], 13, TEXTE, True, fond=SURFACE).pack(fill="x")
    if a.get("grade"):
        libelle(f, a["grade"], 9, GRIS, fond=SURFACE).pack(fill="x")
    libelle(f, "Articles", 9, ETEINT, fond=SURFACE).pack(fill="x", pady=(10, 2))
    for x in a.get("articles", []) or []:
        l = tk.Frame(f, bg=SURFACE)
        l.pack(fill="x", pady=1)
        libelle(l, x.get("article", ""), 10, TEXTE, fond=SURFACE).pack(side="left")
        details = " · ".join(v for v in (x.get("taille", ""), f"x{x['qte']}" if int(x.get("qte") or 1) > 1 else "", hab_fr(x.get("date"))) if v)
        libelle(l, details, 10, CYAN, fond=SURFACE).pack(side="right")
    if not a.get("articles"):
        libelle(f, "Aucun article noté.", 10, GRIS, fond=SURFACE).pack(fill="x")
    dem = hab_demandes_agent(a, self.hab.get("demandes", []))
    if dem:
        libelle(f, "Demandes e-Atal", 9, ETEINT, fond=SURFACE).pack(fill="x", pady=(12, 2))
        for d in dem[:6]:
            couleur = ROSE if hab_demande_en_cours(d) else GRIS
            libelle(f, f"{hab_fr(d.get('saisie'))} · {d.get('objet', '')} · {d.get('livraison') or d.get('etat', '')}", 9, couleur,
                    fond=SURFACE, largeur=300).pack(fill="x")
    cmd = [c for c in self.hab.get("commandes", []) if c.get("agent") and hab_sans_accents(c["agent"]) == hab_sans_accents(a["nom"])
           and hab_recu(c) < int(c.get("qte", 0))]
    if cmd:
        libelle(f, "Commandes en attente", 9, ETEINT, fond=SURFACE).pack(fill="x", pady=(12, 2))
        for c in cmd[:6]:
            libelle(f, f"{c.get('article', '')} · {c.get('taille', '')} · x{c['qte']} · le {hab_fr(c.get('date'))}", 9, ORANGE,
                    fond=SURFACE, largeur=300).pack(fill="x")
    if a.get("notes"):
        libelle(f, a["notes"], 9, GRIS, fond=SURFACE, largeur=300).pack(fill="x", pady=(10, 0))
    b = tk.Frame(f, bg=SURFACE)
    b.pack(fill="x", side="bottom")
    Bouton(b, "Commander", lambda: self.hab_form_commande(agent=a["nom"]), "principal", petit=True).pack(side="left", padx=(0, 8))
    Bouton(b, "Modifier", lambda: self.hab_form_agent(a), petit=True).pack(side="left")
    Bouton(b, "Supprimer", lambda: self.hab_supprimer_agent(a), petit=True).pack(side="left", padx=8)


@methode
def hab_form_agent(self, a=None):
    f, corps, boutons = self.hab_fenetre("Modifier l'agent" if a else "Nouvel agent")
    nom = hab_champ(corps, "Nom et prénom", (a or {}).get("nom", ""), 30)
    grade = hab_champ(corps, "Grade", (a or {}).get("grade", ""), 14, colonne=1)
    libelle(corps, "Articles (article, taille, quantité, remis le JJ/MM/AAAA)", 9, GRIS).grid(row=2, column=0, columnspan=2, sticky="w", pady=(12, 2))
    zone = tk.Frame(corps, bg=CARTE)
    zone.grid(row=3, column=0, columnspan=2, sticky="ew")
    lignes = []
    noms_articles = [x["nom"] for x in self.hab["articles"]]
    noms_articles += [c["nom"] for c in self.hab.get("catalogue", []) if hab_sans_accents(c["nom"]) not in {hab_sans_accents(x) for x in noms_articles}]

    def ajouter(article="", taille="", qte=1, date=""):
        l = tk.Frame(zone, bg=CARTE)
        l.pack(fill="x", pady=2)
        ca = ttk.Combobox(l, values=noms_articles, width=22, font=police(10))
        ca.set(article)
        ct = ttk.Combobox(l, values=hab_tailles_connues(article, self.hab["articles"], self.hab.get("catalogue", [])), width=7, font=police(10))
        ct.set(taille)
        cq, cd = champ(l, 4, valeur=qte), champ(l, 11, valeur=date)
        ca.bind("<<ComboboxSelected>>", lambda e: ct.configure(values=hab_tailles_connues(ca.get(), self.hab["articles"], self.hab.get("catalogue", []))))
        ca.pack(side="left")
        ct.pack(side="left", padx=(6, 0))
        for c in (cq, cd):
            c.pack(side="left", padx=(6, 0), ipady=3)
        ligne = (l, ca, ct, cq, cd)
        lignes.append(ligne)

        def retirer():
            lignes.remove(ligne)
            l.destroy()
        Bouton(l, "×", retirer, petit=True).pack(side="left", padx=(6, 0))
    for x in (a or {}).get("articles", []):
        ajouter(x.get("article", ""), x.get("taille", ""), x.get("qte", 1), hab_fr(x.get("date")))
    if not lignes:
        ajouter()
    Bouton(corps, "Ajouter un article", lambda: ajouter(), petit=True).grid(row=4, column=0, sticky="w", pady=(6, 0))
    notes = hab_champ(corps, "Notes", (a or {}).get("notes", ""), 46, ligne=3)
    notes.grid(columnspan=2)

    def valider():
        n = " ".join(nom.get().split())
        if not n:
            return messagebox.showwarning("Agent", "Donne le nom de l'agent.", parent=f)
        if any(hab_sans_accents(x["nom"]) == hab_sans_accents(n) and x is not a for x in self.hab["agents"]):
            return messagebox.showwarning("Agent", f"{n} existe déjà.", parent=f)
        articles = []
        for _, ca, ct, cq, cd in lignes:
            if not ca.get().strip():
                continue
            q, d = hab_nombre(cq.get() or 1, 1), hab_lire_date(cd.get()) if cd.get().strip() else ""
            if q is None or d is None:
                return messagebox.showwarning("Agent", f"Ligne « {ca.get().strip()} » : quantité (1 ou plus) ou date (JJ/MM/AAAA) à corriger.", parent=f)
            articles.append({"article": ca.get().strip(), "taille": ct.get().strip(), "qte": q, "date": d})
            hab_retenir_taille(self.hab, ca.get(), ct.get())
        nouveau = {"id": (a or {}).get("id") or hab_id("g"), "nom": n, "grade": grade.get().strip(), "notes": notes.get().strip(), "articles": articles}
        if a:
            self.hab["agents"] = [nouveau if x is a else x for x in self.hab["agents"]]
        else:
            self.hab["agents"].append(nouveau)
        self.hab["agents"].sort(key=lambda x: hab_sans_accents(x["nom"]))
        self.hab_agent_choisi = nouveau
        f.destroy()
        self.hab_sauver()
        self.toast("Agent enregistré")
    Bouton(boutons, "Enregistrer", valider, "principal").pack(side="right")
    Bouton(boutons, "Annuler", f.destroy).pack(side="right", padx=8)
    self.hab_valider = valider
    return f, nom, grade, lignes, notes, ajouter


@methode
def hab_supprimer_agent(self, a):
    if messagebox.askyesno("Supprimer", f"Retirer {a['nom']} de la liste des agents ?", parent=self.racine):
        self.hab["agents"] = [x for x in self.hab["agents"] if x is not a]
        self.hab_agent_choisi = None
        self.hab_sauver()


@methode
def hab_fiche_catalogue(self, f, c):
    libelle(f, c["nom"], 13, TEXTE, True, fond=SURFACE, largeur=300).pack(fill="x")
    if c.get("code"):
        libelle(f, c["code"], 9, GRIS, fond=SURFACE).pack(fill="x")
    init, maxi = c.get("init", ""), c.get("max", "")
    libelle(f, f"Dotation : {init}" + ("" if init == maxi else f" (jusqu'à {maxi})"), 10, TEXTE, fond=SURFACE).pack(fill="x", pady=(10, 0))
    libelle(f, "Tailles", 9, ETEINT, fond=SURFACE).pack(fill="x", pady=(10, 2))
    libelle(f, " · ".join(c.get("tailles", [])) or "Aucune taille notée.", 10, CYAN if c.get("tailles") else GRIS,
            fond=SURFACE, largeur=300).pack(fill="x")
    qui = [a["nom"] for a in self.hab.get("agents", []) if any(hab_sans_accents(x.get("article", "")) == hab_sans_accents(c["nom"]) for x in a.get("articles", []))]
    if qui:
        libelle(f, f"Noté chez {hab_pluriel(len(qui), 'agent')}", 9, ETEINT, fond=SURFACE).pack(fill="x", pady=(10, 2))
        libelle(f, ", ".join(qui), 9, GRIS, fond=SURFACE, largeur=300).pack(fill="x")
    b = tk.Frame(f, bg=SURFACE)
    b.pack(fill="x", side="bottom")
    Bouton(b, "Modifier", lambda: self.hab_form_catalogue(c), "principal", petit=True).pack(side="left")
    Bouton(b, "Retirer", lambda: self.hab_supprimer_catalogue(c), petit=True).pack(side="left", padx=8)


@methode
def hab_form_catalogue(self, c=None):
    f, corps, boutons = self.hab_fenetre("Modifier l'article" if c else "Nouvel article du catalogue")
    nom = hab_champ(corps, "Article", (c or {}).get("nom", ""), 34)
    code = hab_champ(corps, "Code (facultatif)", (c or {}).get("code", ""), 18, colonne=1)
    init = hab_champ(corps, "Dotation initiale", (c or {}).get("init", 1), 8, ligne=1)
    maxi = hab_champ(corps, "Dotation max", (c or {}).get("max", 1), 8, ligne=1, colonne=1)
    libelle(corps, "Tailles", 9, GRIS).grid(row=4, column=0, columnspan=2, sticky="w", pady=(12, 2))
    zone = tk.Frame(corps, bg=CARTE)
    zone.grid(row=5, column=0, columnspan=2, sticky="ew")
    lignes = []

    def ajouter(taille=""):
        if len(lignes) % 6 == 0:
            rangee = tk.Frame(zone, bg=CARTE)
            rangee.pack(fill="x", pady=2)
        else:
            rangee = zone.winfo_children()[-1]
        l = tk.Frame(rangee, bg=CARTE)
        l.pack(side="left", padx=(0, 6))
        ct = champ(l, 6, valeur=taille)
        ct.pack(side="left", ipady=3)
        paire = (l, ct)
        lignes.append(paire)

        def retirer():
            lignes.remove(paire)
            l.destroy()
        Bouton(l, "×", retirer, petit=True).pack(side="left")
        return ct
    for t in (c or {}).get("tailles", []):
        ajouter(t)
    Bouton(corps, "Ajouter une taille", lambda: ajouter().focus_set(), petit=True).grid(row=6, column=0, sticky="w", pady=(6, 0))

    def valider():
        n = " ".join(nom.get().split())
        if not n:
            return messagebox.showwarning("Catalogue", "Donne le nom de l'article.", parent=f)
        if any(hab_sans_accents(x["nom"]) == hab_sans_accents(n) and x is not c for x in self.hab["catalogue"]):
            return messagebox.showwarning("Catalogue", f"{n} est déjà dans le catalogue.", parent=f)
        i, m = hab_nombre(init.get() or 0), hab_nombre(maxi.get() or 0)
        if i is None or m is None:
            return messagebox.showwarning("Catalogue", "Les dotations sont des nombres (0 ou plus).", parent=f)
        tailles = []
        for _, ct in lignes:
            t = ct.get().strip()
            if t and t not in tailles:
                tailles.append(t)
        nouveau = {"id": (c or {}).get("id") or hab_id("c"), "code": code.get().strip(), "nom": n, "init": i, "max": max(i, m), "tailles": tailles}
        if c:
            self.hab["catalogue"] = [nouveau if x is c else x for x in self.hab["catalogue"]]
            if hab_sans_accents(c["nom"]) != hab_sans_accents(n):   # renommé : les agents suivent
                for a in self.hab.get("agents", []):
                    for x in a.get("articles", []):
                        if hab_sans_accents(x.get("article", "")) == hab_sans_accents(c["nom"]):
                            x["article"] = n
        else:
            self.hab["catalogue"].append(nouveau)
        self.hab_cat_choisi = nouveau
        f.destroy()
        self.hab_sauver()
        self.toast("Catalogue enregistré")
    Bouton(boutons, "Enregistrer", valider, "principal").pack(side="right")
    Bouton(boutons, "Annuler", f.destroy).pack(side="right", padx=8)
    self.hab_valider = valider
    return f, nom, code, init, maxi, lignes, ajouter


@methode
def hab_supprimer_catalogue(self, c):
    if messagebox.askyesno("Retirer", f"Retirer « {c['nom']} » du catalogue ?\nLes articles déjà notés chez les agents restent.", parent=self.racine):
        self.hab["catalogue"] = [x for x in self.hab["catalogue"] if x is not c]
        self.hab_cat_choisi = None
        self.hab_sauver()


@methode
def hab_importer_agents(self, chemin=None):
    chemin = chemin or filedialog.askopenfilename(parent=self.racine, title="Ta liste d'agents (Excel)",
                                                  filetypes=[("Excel ou CSV", "*.xlsx *.xls *.csv *.txt"), ("Tous les fichiers", "*.*")])
    if not chemin:
        return
    try:
        trouves = hab_lire_agents(hab_lignes_fichier(chemin))
    except Exception as e:
        journal(f"Habillement : liste d'agents illisible ({e})")
        return messagebox.showwarning("Agents", "Ce fichier ne se lit pas. Enregistre-le en .xlsx depuis Excel et réessaie.", parent=self.racine)
    if not trouves:
        return messagebox.showwarning("Agents", "Aucun agent trouvé. Il faut une colonne « Agent » ou « Nom », et soit une colonne "
                                                "« Article » (+ « Taille »), soit une colonne par article avec la taille dedans.", parent=self.racine)
    self.hab["agents"], ajout, maj = hab_fusionner_agents(self.hab.get("agents", []), trouves)
    self.hab_sauver()
    self.toast(f"Agents : {ajout} ajouté{'s' if ajout > 1 else ''}, {maj} mis à jour")
    return ajout, maj


# ---------- Historique (e-Atal) ----------

@methode
def hab_page_historique(self, cadre):
    haut = tk.Frame(cadre, bg=CARTE)
    haut.pack(fill="x")
    self.hab_btn_hist = {}
    for cle in ("finies",):   # les demandes en cours sont dans Commandes > Demandes e-Atal
        b = tk.Label(haut, text="", bg=CARTE, fg=GRIS, font=police(10), padx=12, pady=6, cursor="hand2")
        b.pack(side="left", padx=(0, 4))
        b.bind("<Button-1>", lambda e, k=cle: self.hab_aller_historique(k))
        self.hab_btn_hist[cle] = b
    Bouton(haut, "Importer d'e-Atal", self.hab_form_import, "principal", petit=True).pack(side="right")
    self.hab_champ_cherche = champ(haut, 22)
    self.hab_champ_cherche.pack(side="right", padx=8, ipady=3)
    self.hab_champ_cherche.bind("<KeyRelease>", lambda e: (setattr(self, "hab_cherche", self.hab_champ_cherche.get().strip()), self.hab_maj_historique()))
    libelle(haut, "Chercher", 9, GRIS).pack(side="right")
    libelle(cadre, "Sur e-Atal (e-HOM > Suivi de mes demandes) : exporte la liste en Excel avec « Editions », puis « Importer d'e-Atal » > "
                   "« Ouvrir un fichier… ». Ici, tes demandes terminées ; celles en cours sont dans Commandes > Demandes e-Atal. Double-clic pour modifier.",
            9, GRIS, largeur=860).pack(fill="x", pady=(8, 6))
    liste = tk.Frame(cadre, bg=CARTE)
    liste.pack(fill="both", expand=True)
    colonnes = (("num", "N° e-Atal", 100, "w"), ("saisie", "Saisie le", 80, "w"), ("objet", "Objet", 165, "w"),
                ("agent", "Agent", 130, "w"), ("desc", "Description", 140, "w"), ("etat", "État", 110, "w"), ("livr", "Livraison", 80, "w"))
    t = self.hab_table_hist = ttk.Treeview(liste, columns=[c[0] for c in colonnes], show="headings", height=14, selectmode="browse")
    for cle, titre, larg, ancre in colonnes:
        t.heading(cle, text=titre, anchor=ancre)
        t.column(cle, width=larg, anchor=ancre, stretch=cle == "desc")
    t.tag_configure("livree", foreground=VERT)
    t.tag_configure("attente", foreground=ROSE)
    t.tag_configure("refusee", foreground=ROUGE)
    defile = ttk.Scrollbar(liste, orient="vertical", command=t.yview)
    t.configure(yscrollcommand=defile.set)
    defile.pack(side="right", fill="y")
    t.pack(side="left", fill="both", expand=True)
    t.bind("<Double-1>", lambda e: self.hab_modifier_demande())
    bas = tk.Frame(cadre, bg=CARTE)
    bas.pack(fill="x", pady=(10, 0))
    Bouton(bas, "Modifier", self.hab_modifier_demande, petit=True).pack(side="left", padx=(0, 8))
    Bouton(bas, "Supprimer", self.hab_supprimer_demande, petit=True).pack(side="left", padx=(0, 8))
    Bouton(bas, "Exporter pour Excel", self.hab_exporter, petit=True).pack(side="left")
    self.hab_pied_hist = libelle(bas, "", 9, ETEINT)
    self.hab_pied_hist.pack(side="right")
    self.hab_maj_historique()


@methode
def hab_aller_historique(self, vue):
    if vue == "cours":   # les demandes en cours vivent dans Commandes
        return self.hab_aller_commandes("eatal")
    self.hab_vue_hist = "finies"
    if self.mode != "habillement" or self.nav_hab.actuelle != "Historique":
        self.aller_hab("Historique")
    else:
        self.hab_maj_historique()


@methode
def hab_maj_historique(self):
    demandes = self.hab.get("demandes", [])
    en_cours = [d for d in demandes if hab_demande_en_cours(d)]
    finies = [d for d in demandes if not hab_demande_en_cours(d)]
    self.hab_btn_hist["finies"].config(text=f"Passées · {len(finies)}", bg=SURFACE, fg=ACCENT)
    lignes = finies
    if self.hab_cherche:
        cle = hab_sans_accents(self.hab_cherche)
        lignes = [d for d in lignes if cle in hab_sans_accents(" ".join(str(v) for v in d.values()))]
    t = self.hab_table_hist
    t.delete(*t.get_children())
    for d in lignes:
        tag = {"Livrée": "livree", "Refusée": "refusee"}.get(d.get("livraison"), "attente" if hab_demande_en_cours(d) else "")
        t.insert("", "end", iid=d["num"], tags=(tag,) if tag else (),
                 values=(d["num"], hab_fr(d.get("saisie")), d.get("objet", ""), d.get("agent", ""), d.get("description", ""),
                         d.get("etat", ""), d.get("livraison", "")))
    livrees = sum(1 for d in demandes if d.get("livraison") == "Livrée")
    self.hab_pied_hist.config(text=f"{hab_pluriel(len(demandes), 'demande')} · {livrees} livrée{'s' if livrees > 1 else ''} · "
                                   f"{len(en_cours)} en cours" + (f" · import du {hab_fr(self.hab.get('import_eatal'))}" if self.hab.get("import_eatal") else ""))


@methode
def hab_form_import(self):
    f, corps, boutons = self.hab_fenetre("Importer d'e-Atal", "Le plus simple : sur e-Atal (e-HOM > Suivi de mes demandes), exporte en Excel avec « Editions », puis « Ouvrir un fichier… ». "
                                                         "Sinon : Ctrl+A, Ctrl+C sur la page, et colle ici (Ctrl+V). Fais-le pour chaque page de la liste.")
    zone = tk.Text(corps, width=70, height=12, bg=CHAMP, fg=TEXTE, insertbackground=TEXTE, relief="flat", font=police(9),
                   highlightthickness=1, highlightbackground=BORD, highlightcolor=ACCENT, wrap="word")
    zone.pack(fill="both", expand=True)
    zone.focus_set()
    info = libelle(corps, "", 9, GRIS)
    info.pack(fill="x", pady=(6, 0))

    def ouvrir():
        chemin = filedialog.askopenfilename(parent=f, title="Fichier exporté d'e-Atal",
                                            filetypes=[("Excel, page web ou texte", "*.xls *.xlsx *.htm *.html *.csv *.txt"), ("Tous les fichiers", "*.*")])
        if not chemin:
            return
        info.config(text="Lecture du fichier…", fg=GRIS)
        f.update_idletasks()
        try:
            trouvees = hab_lire_fichier(chemin)
        except Exception as e:
            journal(f"Habillement : import e-Atal impossible ({e})")
            info.config(text="")
            return messagebox.showwarning("Importer", "Ce fichier ne se lit pas.\nUtilise le copier-coller depuis la page e-Atal (Ctrl+A, Ctrl+C).", parent=f)
        if not trouvees:
            info.config(text="")
            return messagebox.showwarning("Importer", "Aucune demande trouvée dans ce fichier (il faut les n° e-Atal qui commencent par DIH).", parent=f)
        importer(trouvees)

    def valider():
        trouvees = hab_lire_eatal(zone.get("1.0", "end"))
        if not trouvees:
            return messagebox.showwarning("Importer", "Aucune demande trouvée (il faut les n° e-Atal qui commencent par DIH).", parent=f)
        importer(trouvees)

    def importer(trouvees):
        self.hab["demandes"], ajout, maj = hab_fusionner_demandes(self.hab.get("demandes", []), trouvees)
        self.hab["import_eatal"] = hab_aujourdhui()
        recues = hab_suivre_eatal(self.hab)
        f.destroy()
        self.hab_sauver()
        self.toast(f"e-Atal : {ajout} nouvelle{'s' if ajout > 1 else ''}, {maj} mise{'s' if maj > 1 else ''} à jour"
                   + (f", {hab_pluriel(recues, 'commande')} livrée{'s' if recues > 1 else ''}" if recues else ""))
        if self.mode == "habillement" and self.nav_hab.actuelle == "Commandes":
            self.hab_maj_commandes()
        else:
            self.hab_aller_historique("finies")
    Bouton(boutons, "Importer", valider, "principal").pack(side="right")
    Bouton(boutons, "Annuler", f.destroy).pack(side="right", padx=8)
    Bouton(boutons, "Ouvrir un fichier…", ouvrir, petit=True).pack(side="left")
    self.hab_valider = valider
    self.hab_import_ouvrir = ouvrir
    return f, zone


@methode
def hab_demande_choisie(self):
    choix = self.hab_table_hist.selection()
    return next((d for d in self.hab.get("demandes", []) if choix and d["num"] == choix[0]), None)


@methode
def hab_modifier_demande(self, d=None):
    d = d or self.hab_demande_choisie()
    if d is None:
        return self.toast("Choisis une demande dans la liste", "attention")
    f, corps, boutons = self.hab_fenetre(f"Demande {d['num']}", f"N° Atal {d.get('atal') or '-'} · saisie le {hab_fr(d.get('saisie')) or '-'}")
    objet = hab_champ(corps, "Objet", d.get("objet", ""), 24)
    libelle(corps, "Agent", 9, GRIS).grid(row=0, column=1, sticky="w", pady=(8, 2))
    agent = ttk.Combobox(corps, width=22, font=police(10), values=[a["nom"] for a in self.hab.get("agents", [])])
    agent.set(d.get("agent", ""))
    agent.grid(row=1, column=1, sticky="ew", padx=(0, 12), ipady=1)
    # l'article et la taille demandés (catalogue + tes articles)
    noms_art = [x["nom"] for x in self.hab.get("catalogue", [])]
    noms_art += [a["nom"] for a in self.hab["articles"] if a["nom"] not in noms_art]
    libelle(corps, "Article", 9, GRIS).grid(row=2, column=0, sticky="w", pady=(8, 2))
    article = ttk.Combobox(corps, width=22, font=police(10), values=noms_art)
    article.set(d.get("article", ""))
    article.grid(row=3, column=0, sticky="ew", padx=(0, 12), ipady=1)
    libelle(corps, "Taille", 9, GRIS).grid(row=2, column=1, sticky="w", pady=(8, 2))
    taille = ttk.Combobox(corps, width=22, font=police(10),
                          values=hab_tailles_connues(d.get("article", ""), self.hab["articles"], self.hab.get("catalogue", [])))
    taille.set(d.get("taille", ""))
    taille.grid(row=3, column=1, sticky="ew", padx=(0, 12), ipady=1)
    article.bind("<<ComboboxSelected>>", lambda e: taille.configure(
        values=hab_tailles_connues(article.get(), self.hab["articles"], self.hab.get("catalogue", []))))
    etat = hab_champ(corps, "État", d.get("etat", ""), 24, ligne=2)
    livr = hab_liste(corps, "Livraison", ["En attente", "Partielle", "Livrée", "Refusée"], d.get("livraison", "En attente"), 24, ligne=2, colonne=1)
    desc = hab_champ(corps, "Description", d.get("description", ""), 52, ligne=3)
    desc.grid(columnspan=2)

    def valider():
        d.update(objet=objet.get().strip(), agent=" ".join(agent.get().split()), etat=etat.get().strip(), livraison=livr.get(),
                 description=desc.get().strip(), modif=hab_aujourdhui(),
                 article=" ".join(article.get().split()), taille=taille.get().strip())
        hab_retenir_taille(self.hab, d["article"], d["taille"])
        f.destroy()
        self.hab_sauver()
        self.toast("Demande modifiée")
    Bouton(boutons, "Enregistrer", valider, "principal").pack(side="right")
    Bouton(boutons, "Annuler", f.destroy).pack(side="right", padx=8)
    self.hab_valider = valider
    return f, objet, agent, etat, livr, desc, article, taille


@methode
def hab_supprimer_demande(self, d=None):
    d = d or self.hab_demande_choisie()
    if d is None:
        return self.toast("Choisis une demande dans la liste", "attention")
    if messagebox.askyesno("Supprimer", f"Retirer la demande {d['num']} de l'historique ? (Elle reste sur e-Atal.)", parent=self.racine):
        self.hab["demandes"] = [x for x in self.hab["demandes"] if x["num"] != d["num"]]
        self.hab_sauver()


@methode
def hab_page_recap(self, cadre):
    libelle(cadre, "Cycle en cours, par article et par taille", 12, TEXTE, True).pack(fill="x")
    libelle(cadre, "Chaque article a son propre cycle : seules les commandes passées depuis son début comptent.",
            9, GRIS).pack(fill="x", pady=(2, 8))
    liste = tk.Frame(cadre, bg=CARTE)
    liste.pack(fill="both", expand=True)
    colonnes = (("article", "Article", 220, "w"), ("taille", "Taille", 80, "w"), ("dot", "Dotation", 80, "e"),
                ("cm", "Commandé", 90, "e"), ("rc", "Reçu", 80, "e"), ("reste", "Reste", 80, "e"), ("ech", "Échéance", 110, "e"))
    self.hab_table_recap = ttk.Treeview(liste, columns=[c[0] for c in colonnes], show="headings", height=14, selectmode="none")
    for cle, titre, larg, ancre in colonnes:
        self.hab_table_recap.heading(cle, text=titre, anchor=ancre)
        self.hab_table_recap.column(cle, width=larg, anchor=ancre, stretch=cle == "article")
    self.hab_table_recap.tag_configure("fini", foreground=VERT)
    defile = ttk.Scrollbar(liste, orient="vertical", command=self.hab_table_recap.yview)
    self.hab_table_recap.configure(yscrollcommand=defile.set)
    defile.pack(side="right", fill="y")
    self.hab_table_recap.pack(side="left", fill="both", expand=True)
    bas = tk.Frame(cadre, bg=CARTE)
    bas.pack(fill="x", pady=(10, 0))
    Bouton(bas, "Exporter pour Excel", self.hab_exporter, "principal", petit=True).pack(side="left", padx=(0, 8))
    Bouton(bas, "Copier le récap", self.hab_copier, petit=True).pack(side="left")
    self.hab_pied_recap = libelle(bas, "", 9, ETEINT)
    self.hab_pied_recap.pack(side="right")
    self.hab_maj_recap()


@methode
def hab_maj_recap(self):
    t = self.hab_table_recap
    t.delete(*t.get_children())
    for ligne in hab_lignes_recap(self.hab["articles"], self.hab["commandes"]):
        t.insert("", "end", values=ligne, tags=("fini",) if not ligne[5] else ())
    g = hab_global(self.hab["articles"], self.hab["commandes"])
    self.hab_pied_recap.config(text=f"{g['rc']} / {g['tot']} pièces reçues · {g['att']} en livraison · {g['acmd']} à commander")


@methode
def hab_exporter(self):
    dossier = Path.home() / "Documents"
    chemin = filedialog.asksaveasfilename(
        parent=self.racine, title="Exporter l'habillement pour Excel", defaultextension=".xlsx",
        initialdir=str(dossier if dossier.exists() else Path.home()),
        initialfile=f"habillement-{hab_aujourdhui()}.xlsx",
        filetypes=[("Classeur Excel", "*.xlsx"), ("Fichier CSV (récap seul)", "*.csv")])
    if not chemin:
        return
    try:
        if chemin.lower().endswith(".csv"):
            Path(chemin).write_text(hab_csv(self.hab["articles"], self.hab["commandes"]), encoding="utf-8", newline="")
        else:
            Path(chemin).write_bytes(hab_xlsx(hab_feuilles(self.hab["articles"], self.hab["commandes"], demandes=self.hab.get("demandes", []),
                                                           agents=self.hab.get("agents", []), catalogue=self.hab.get("catalogue", []))))
    except OSError as e:
        messagebox.showerror("Export", f"Impossible d'écrire le fichier :\n{e}", parent=self.racine)
        return
    self.hab_dernier_export = chemin
    self.toast("Exporté : récap, articles, commandes, réceptions, historique e-Atal et agents" if chemin.lower().endswith(".xlsx") else "Récap exporté")


@methode
def hab_copier(self):
    self.racine.clipboard_clear()
    self.racine.clipboard_append(hab_texte(self.hab["articles"], self.hab["commandes"]))
    self.toast("Récap copié : colle-le où tu veux (Ctrl+V)")


@methode
def hab_copier_relance(self):
    texte = hab_texte_relance(self.hab["articles"], self.hab["commandes"])
    if not texte:
        return self.toast("Aucune commande en attente : rien à relancer")
    self.racine.clipboard_clear()
    self.racine.clipboard_append(texte)
    self.toast("Message copié : colle-le dans ton mail ou ton SMS au magasin (Ctrl+V)")


# ---------- les fenêtres de saisie ----------

@methode
def hab_fenetre(self, titre, sous_titre=""):
    """Une petite fenêtre au style de l'appli, devant la boîte. Renvoie (fenêtre, cadre à remplir, cadre des boutons)."""
    f = tk.Toplevel(self.racine, bg=CARTE, padx=22, pady=18)
    f.title(titre)
    f.transient(self.racine)
    f.resizable(False, False)
    f.geometry(f"+{self.racine.winfo_rootx() + 300}+{self.racine.winfo_rooty() + 90}")
    libelle(f, titre, 14, TEXTE, True).pack(fill="x")
    if sous_titre:
        libelle(f, sous_titre, 9, GRIS, largeur=420).pack(fill="x", pady=(2, 0))
    corps = tk.Frame(f, bg=CARTE)
    corps.pack(fill="x", pady=(8, 0))
    boutons = tk.Frame(f, bg=CARTE)
    boutons.pack(fill="x", pady=(16, 0))
    f.bind("<Escape>", lambda e: f.destroy())
    self.hab_fenetre_ouverte = f
    return f, corps, boutons


def hab_champ(parent, titre, valeur="", largeur=24, ligne=0, colonne=0):
    libelle(parent, titre, 9, GRIS).grid(row=ligne * 2, column=colonne, sticky="w", pady=(8, 2), padx=(0, 12))
    c = champ(parent, largeur, valeur=valeur)
    c.grid(row=ligne * 2 + 1, column=colonne, sticky="ew", padx=(0, 12), ipady=3)
    return c


def hab_liste(parent, titre, valeurs, valeur="", largeur=24, ligne=0, colonne=0):
    libelle(parent, titre, 9, GRIS).grid(row=ligne * 2, column=colonne, sticky="w", pady=(8, 2), padx=(0, 12))
    c = ttk.Combobox(parent, state="readonly", values=list(valeurs), width=largeur - 2, font=police(10))
    if valeur in valeurs:
        c.set(valeur)
    elif valeurs:
        c.current(0)
    c.grid(row=ligne * 2 + 1, column=colonne, sticky="ew", padx=(0, 12))
    return c


def hab_nombre(texte, mini=0):
    try:
        n = int(str(texte).strip())
    except ValueError:
        return None
    return n if n >= mini else None


@methode
def hab_form_article(self, a=None):
    f, corps, boutons = self.hab_fenetre("Modifier l'article" if a else "Nouvel article")
    nom = hab_champ(corps, "Nom", a["nom"] if a else "", 40)
    nom.grid(columnspan=2)
    mois = hab_champ(corps, "Renouvellement (mois)", a["periodeMois"] if a else 6, 14, ligne=1)
    debut = hab_champ(corps, "Début du cycle (JJ/MM/AAAA)", hab_fr(a["debutCycle"]) if a else hab_fr(hab_aujourdhui()), 18, ligne=1, colonne=1)
    libelle(corps, "Dotation par taille", 9, GRIS).grid(row=4, column=0, columnspan=2, sticky="w", pady=(12, 2))
    zone = tk.Frame(corps, bg=CARTE)
    zone.grid(row=5, column=0, columnspan=2, sticky="ew")
    lignes = []

    def ajouter_taille(taille="", qte=""):
        l = tk.Frame(zone, bg=CARTE)
        l.pack(fill="x", pady=2)
        ct, cq = champ(l, 14, valeur=taille), champ(l, 8, valeur=qte)
        ct.pack(side="left", ipady=3)
        cq.pack(side="left", padx=8, ipady=3)
        paire = (l, ct, cq, taille)   # taille d'origine : si tu la renommes, ses commandes suivent
        lignes.append(paire)

        def retirer():
            if len(lignes) > 1:
                lignes.remove(paire)
                l.destroy()
        Bouton(l, "×", retirer, petit=True).pack(side="left")
    for t in (a["tailles"] if a else [{"taille": "", "qte": ""}]):
        ajouter_taille(t["taille"], t["qte"])
    Bouton(corps, "Ajouter une taille", lambda: ajouter_taille(), petit=True).grid(row=6, column=0, sticky="w", pady=(6, 0))

    def valider():
        n, m, d = nom.get().strip(), hab_nombre(mois.get(), 1), hab_lire_date(debut.get())
        tailles, renommees = [], {}
        for _, ct, cq, origine in lignes:
            if origine and ct.get().strip() and ct.get().strip() != origine:
                renommees[origine] = ct.get().strip()
            if ct.get().strip():
                q = hab_nombre(cq.get() or 0)
                if q is None:
                    return messagebox.showwarning("Article", f"Quantité invalide pour la taille {ct.get().strip()}.", parent=f)
                tailles.append({"taille": ct.get().strip(), "qte": q})
        if not n:
            return messagebox.showwarning("Article", "Donne un nom à l'article.", parent=f)
        if m is None:
            return messagebox.showwarning("Article", "Le renouvellement doit être un nombre de mois (1 ou plus).", parent=f)
        if d is None:
            return messagebox.showwarning("Article", "Date de début invalide. Exemple : 09/12/2026.", parent=f)
        if not tailles:
            return messagebox.showwarning("Article", "Ajoute au moins une taille.", parent=f)
        if len({t["taille"] for t in tailles}) < len(tailles):
            return messagebox.showwarning("Article", "Une même taille est écrite deux fois.", parent=f)
        if a and renommees:
            for c in self.hab["commandes"]:
                if c.get("articleId") == a["id"] and c.get("taille") in renommees:
                    c["taille"] = renommees[c["taille"]]
        nouveau = {"id": a["id"] if a else hab_id("a"), "nom": n, "periodeMois": m, "debutCycle": d, "tailles": tailles}
        if a:
            self.hab["articles"] = [nouveau if x["id"] == a["id"] else x for x in self.hab["articles"]]
        else:
            self.hab["articles"].append(nouveau)
        f.destroy()
        self.hab_sauver()
        self.toast("Article enregistré")

    def supprimer():
        if messagebox.askyesno("Supprimer", f"Supprimer « {a['nom']} » ? Ses commandes restent dans l'historique.", parent=f):
            self.hab["articles"] = [x for x in self.hab["articles"] if x["id"] != a["id"]]
            f.destroy()
            self.hab_sauver()
            self.toast("Article supprimé")
    Bouton(boutons, "Enregistrer", valider, "principal").pack(side="right")
    Bouton(boutons, "Annuler", f.destroy).pack(side="right", padx=8)
    if a:
        Bouton(boutons, "Supprimer l'article", supprimer, "danger", petit=True).pack(side="left")
    self.hab_valider = valider
    return f, nom, mois, debut, lignes


@methode
def hab_form_commande(self, c=None, article=None, agent=None):
    """Une commande pour la dotation collective (articles, ex. surpantalons) ou pour un agent (catalogue)."""
    COLLECTIF = "Dotation collective"
    pour_depart = (c or {}).get("agent") or agent or COLLECTIF
    if pour_depart == COLLECTIF and not self.hab["articles"] and not self.hab.get("agents"):
        self.toast("Ajoute d'abord un article ou un agent", "attention")
        return None
    noms = [a["nom"] for a in self.hab["articles"]]
    noms_cat = [x["nom"] for x in self.hab.get("catalogue", [])]
    id_depart = (c or {}).get("articleId") or article or (self.hab["articles"][0]["id"] if self.hab["articles"] else "")
    depart = next((a for a in self.hab["articles"] if a["id"] == id_depart), self.hab["articles"][0] if self.hab["articles"] else None)
    f, corps, boutons = self.hab_fenetre("Modifier la commande" if c else "Nouvelle commande")
    choix_pour = hab_liste(corps, "Pour", [COLLECTIF] + [a["nom"] for a in self.hab.get("agents", [])], pour_depart, 40)
    choix_pour.grid(columnspan=2)
    libelle(corps, "Article", 9, GRIS).grid(row=2, column=0, sticky="w", pady=(8, 2))
    choix_art = ttk.Combobox(corps, width=38, font=police(10))
    choix_art.grid(row=3, column=0, columnspan=2, sticky="ew", padx=(0, 12), ipady=1)
    if pour_depart == COLLECTIF:
        choix_art.set(depart["nom"] if depart else "")
    else:
        choix_art.set((c or {}).get("article", ""))

    def collectif():
        return choix_pour.get() == COLLECTIF

    def tailles():
        if collectif():
            return next(([t["taille"] for t in a["tailles"]] for a in self.hab["articles"] if a["nom"] == choix_art.get()), [])
        return hab_tailles_connues(choix_art.get(), (), self.hab.get("catalogue", []))
    libelle(corps, "Taille", 9, GRIS).grid(row=4, column=0, sticky="w", pady=(8, 2))
    choix_taille = ttk.Combobox(corps, width=14, font=police(10), values=tailles())
    choix_taille.set((c or {}).get("taille", "") or (tailles()[0] if collectif() and tailles() else ""))
    choix_taille.grid(row=5, column=0, sticky="ew", padx=(0, 12), ipady=1)

    def pour_change(_e=None):
        # collectif : les articles de ta dotation (liste fermée) ; agent : le catalogue (tu peux aussi écrire)
        choix_art.configure(values=noms if collectif() else noms_cat, state="readonly" if collectif() else "normal")
        choix_art.set(depart["nom"] if collectif() and depart else "")
        article_change()
    choix_pour.bind("<<ComboboxSelected>>", pour_change)
    choix_art.configure(values=noms if collectif() else noms_cat, state="readonly" if collectif() else "normal")
    qte = hab_champ(corps, "Quantité", (c or {}).get("qte", 1), 16, ligne=2, colonne=1)
    date = hab_champ(corps, "Date de commande (JJ/MM/AAAA)", hab_fr((c or {}).get("date") or hab_aujourdhui()), 16, ligne=3)
    bon = hab_champ(corps, "N° de bon", (c or {}).get("bon", ""), 16, ligne=3, colonne=1)
    notes = hab_champ(corps, "Notes (fournisseur, remarque)", (c or {}).get("notes", ""), 40, ligne=4)
    notes.grid(columnspan=2)
    # le n° DIH de la demande e-Atal : choisis-la dans tes demandes importées, ou tape le n°
    demandes = sorted(self.hab.get("demandes", []), key=lambda d: (hab_demande_en_cours(d), d.get("saisie", "")), reverse=True)
    choix_dem = [" · ".join(v for v in (d["num"], hab_fr(d.get("saisie")), d.get("objet", ""), d.get("agent", "")) if v) for d in demandes]
    libelle(corps, "Demande e-Atal (n° DIH)", 9, GRIS).grid(row=10, column=0, sticky="w", pady=(8, 2))
    dih = ttk.Combobox(corps, width=38, font=police(10), values=choix_dem)
    dih.grid(row=11, column=0, columnspan=2, sticky="ew", padx=(0, 12), ipady=1)
    dih.set(next((x for x in choix_dem if (c or {}).get("dih") and x.startswith(c["dih"])), (c or {}).get("dih", "")))
    receptions = []   # [(cadre, quantité, date)] : chaque livraison reste modifiable
    if c:
        libelle(corps, "Réceptions (quantité, date)", 9, GRIS).grid(row=12, column=0, columnspan=2, sticky="w", pady=(12, 2))
        zone_rec = tk.Frame(corps, bg=CARTE)
        zone_rec.grid(row=13, column=0, columnspan=2, sticky="ew")

        def ajouter_reception(q="", d=""):
            l = tk.Frame(zone_rec, bg=CARTE)
            l.pack(fill="x", pady=2)
            cq, cd = champ(l, 8, valeur=q), champ(l, 14, valeur=d)
            cq.pack(side="left", ipady=3)
            cd.pack(side="left", padx=8, ipady=3)
            ligne = (l, cq, cd)
            receptions.append(ligne)

            def retirer():
                receptions.remove(ligne)
                l.destroy()
            Bouton(l, "×", retirer, petit=True).pack(side="left")
        for x in c.get("receptions", []):
            ajouter_reception(x.get("qte", ""), hab_fr(x.get("date")))
        Bouton(corps, "Ajouter une réception", lambda: ajouter_reception("", hab_fr(hab_aujourdhui())), petit=True).grid(
            row=14, column=0, sticky="w", pady=(6, 0))

    def article_change(_e=None):
        choix_taille["values"] = tailles()
        choix_taille.current(0) if collectif() and tailles() else choix_taille.set("")
        choix_taille.configure(state="readonly" if collectif() else "normal")
    choix_art.bind("<<ComboboxSelected>>", article_change)
    choix_taille.configure(state="readonly" if collectif() else "normal")

    def valider():
        q, d = hab_nombre(qte.get(), 1), hab_lire_date(date.get())
        if q is None:
            return messagebox.showwarning("Commande", "La quantité doit être un nombre (1 ou plus).", parent=f)
        if d is None:
            return messagebox.showwarning("Commande", "Date invalide. Exemple : 09/12/2026.", parent=f)
        if not choix_art.get().strip():
            return messagebox.showwarning("Commande", "Choisis un article.", parent=f)
        if collectif() and not choix_taille.get():
            return messagebox.showwarning("Commande", "Choisis une taille.", parent=f)
        recues = []
        for _, cq, cd in receptions:
            if not cq.get().strip() and not cd.get().strip():
                continue
            rq, rd = hab_nombre(cq.get(), 1), hab_lire_date(cd.get())
            if rq is None or rd is None:
                return messagebox.showwarning("Commande", "Une réception est mal remplie (quantité 1 ou plus, date JJ/MM/AAAA).", parent=f)
            recues.append({"qte": rq, "date": rd})
        if sum(x["qte"] for x in recues) > q:
            return messagebox.showwarning("Commande", f"Les réceptions dépassent la quantité commandée ({q}).", parent=f)
        nouvelle = {"id": c["id"] if c else hab_id("c"), "taille": choix_taille.get().strip(), "qte": q,
                    "date": d, "bon": bon.get().strip(), "notes": notes.get().strip(),
                    "receptions": recues if c else []}
        n_dih = hab_lire_dih(dih.get()) or hab_lire_dih(bon.get())
        if dih.get().strip() and not n_dih:
            return messagebox.showwarning("Commande", "N° e-Atal à corriger : il commence par DIH (ex. DIH26120231).", parent=f)
        if n_dih:
            nouvelle["dih"] = n_dih
            if c and c.get("recu_eatal") and c.get("dih") == n_dih:
                nouvelle["recu_eatal"] = True
        if collectif():
            nouvelle["articleId"] = next(a for a in self.hab["articles"] if a["nom"] == choix_art.get())["id"]
        else:
            nouvelle.update(agent=choix_pour.get(), article=" ".join(choix_art.get().split()))
            hab_retenir_taille(self.hab, nouvelle["article"], nouvelle["taille"])
            if c and c.get("remis") and c.get("agent") == nouvelle["agent"]:
                nouvelle["remis"] = True
        if c:
            self.hab["commandes"] = [nouvelle if x["id"] == c["id"] else x for x in self.hab["commandes"]]
        else:
            self.hab["commandes"].append(nouvelle)
        f.destroy()
        self.hab_sauver()
        self.toast("Commande enregistrée")
    Bouton(boutons, "Enregistrer", valider, "principal").pack(side="right")
    Bouton(boutons, "Annuler", f.destroy).pack(side="right", padx=8)
    self.hab_valider = valider
    self.hab_receptions_form = receptions
    self.hab_choix_pour = choix_pour
    self.hab_choix_dih = dih
    return f, choix_art, choix_taille, qte, date, bon, notes


@methode
def hab_form_reste(self, id_article):
    """« Commander le reste » : une quantité par taille pas encore commandée, un seul n° de bon."""
    a = next((a for a in self.hab["articles"] if a["id"] == id_article), None)
    if a is None:
        return None
    manque = [t for t in hab_stats(a, self.hab["commandes"])["t"] if t["acmd"]]
    if not manque:
        self.toast("Tout est déjà commandé pour ce cycle")
        return None
    f, corps, boutons = self.hab_fenetre(f"Commander le reste · {a['nom']}", "Une ligne par taille, ajuste les quantités si besoin.")
    champs = []
    for i, t in enumerate(manque):
        champs.append((t["taille"], hab_champ(corps, f"Taille {t['taille']}", t["acmd"], 10, ligne=i // 3, colonne=i % 3)))
    bas = len(manque) // 3 + 1
    date = hab_champ(corps, "Date (JJ/MM/AAAA)", hab_fr(hab_aujourdhui()), 14, ligne=bas)
    bon = hab_champ(corps, "N° de bon", "", 14, ligne=bas, colonne=1)

    def valider():
        d = hab_lire_date(date.get())
        if d is None:
            return messagebox.showwarning("Commande", "Date invalide. Exemple : 09/12/2026.", parent=f)
        quantites = [(taille, hab_nombre(c.get() or 0)) for taille, c in champs]
        if any(q is None for _, q in quantites):
            return messagebox.showwarning("Commande", "Les quantités doivent être des nombres.", parent=f)
        n = 0
        for taille, q in quantites:
            if q > 0:
                self.hab["commandes"].append({"id": hab_id("c"), "articleId": a["id"], "taille": taille, "qte": q,
                                              "date": d, "bon": bon.get().strip(), "notes": "", "receptions": []})
                n += 1
        f.destroy()
        if n:
            self.hab_sauver()
            self.toast(f"{hab_pluriel(n, 'commande')} enregistrée{'s' if n > 1 else ''}")
    Bouton(boutons, "Commander", valider, "principal").pack(side="right")
    Bouton(boutons, "Annuler", f.destroy).pack(side="right", padx=8)
    self.hab_valider = valider
    return f, champs, date, bon


@methode
def hab_form_reception(self, c):
    reste = int(c["qte"]) - hab_recu(c)
    f, corps, boutons = self.hab_fenetre("Réceptionner", f"Taille {c['taille']} · {hab_pluriel(reste, 'pièce')} attendue{'s' if reste > 1 else ''}")
    qte = hab_champ(corps, "Quantité reçue", reste, 14)
    date = hab_champ(corps, "Date de réception (JJ/MM/AAAA)", hab_fr(hab_aujourdhui()), 18, colonne=1)

    def valider():
        q, d = hab_nombre(qte.get(), 1), hab_lire_date(date.get())
        if q is None or q > reste:
            return messagebox.showwarning("Réception", f"La quantité reçue va de 1 à {reste}.", parent=f)
        if d is None:
            return messagebox.showwarning("Réception", "Date invalide. Exemple : 09/12/2026.", parent=f)
        c.setdefault("receptions", []).append({"qte": q, "date": d})
        f.destroy()
        self.hab_sauver()
        self.toast("Réception notée" if q == reste else f"Réception partielle notée : {reste - q} encore attendue{'s' if reste - q > 1 else ''}")
    Bouton(boutons, "Réceptionner", valider, "principal").pack(side="right")
    Bouton(boutons, "Annuler", f.destroy).pack(side="right", padx=8)
    self.hab_valider = valider
    return f, qte, date


# =============================================================
#  📡 LE PETIT SERVEUR
#  Il ne répond qu'à ce PC (adresse 127.0.0.1) : c'est le plugin Stream Deck
#  qui lui parle. Il refuse aussi les pages web ouvertes dans le navigateur
#  (en-tête Origin d'un autre site) et les noms de serveur inconnus (en-tête Host).
#  Il tourne dans son propre fil : il ne touche jamais à l'affichage,
#  il dépose ses demandes dans la file.
# =============================================================

HOTES_AUTORISES = ("127.0.0.1", "localhost")
ORIGINES_AUTORISEES = re.compile(r"https?://(127\.0\.0\.1|localhost)(:\d+)?", re.IGNORECASE)


class ServeurLocal(http.server.BaseHTTPRequestHandler):
    app = None   # la boîte à outils, remplie au démarrage

    def log_message(self, *args):   # pas de messages dans la console
        pass

    def local(self):
        return self.client_address[0] in ("127.0.0.1", "::1")

    def origine_autorisee(self):
        """False si la demande ne vient pas du plugin : elle porte un en-tête Origin d'un autre site
        (une page web qui essaie de piloter le PC), ou un en-tête Host qui n'est pas celui de ce PC.
        Le plugin Stream Deck n'envoie pas d'Origin ; « null » et 127.0.0.1 / localhost passent."""
        nom, _, port = (self.headers.get("Host") or "").strip().lower().partition(":")
        if nom not in HOTES_AUTORISES or port not in ("", str(PORT_SERVEUR)):
            return False
        origine = self.headers.get("Origin")
        if origine is None or origine.strip().lower() == "null":
            return True
        return ORIGINES_AUTORISEES.fullmatch(origine.strip()) is not None

    def repondre(self, code, donnees, type_contenu="application/json; charset=utf-8"):
        corps = donnees if isinstance(donnees, bytes) else json.dumps(donnees, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", type_contenu)
        self.end_headers()
        self.wfile.write(corps)

    def do_OPTIONS(self):
        if not self.origine_autorisee():
            self.repondre(403, {"erreur": "interdit"})
            return
        self.repondre(204, b"")

    def do_GET(self):
        if not self.origine_autorisee():
            self.repondre(403, {"erreur": "interdit"})
            return
        if self.path == "/api/etat":
            if self.local():
                self.app.dernier_appel_local = time.time()   # le Stream Deck vient de passer : il est bien relié
            self.repondre(200, self.app.etat_pour_api())
        elif self.path == "/api/ping":
            self.repondre(200, self.app.ping_pour_api())
        elif self.path == "/api/profils":
            self.repondre(200, {"profils": list(REGLAGES["profils"]), "actif": REGLAGES.get("profil_actif")})
        else:
            self.repondre(404, {"erreur": "inconnu"})

    def do_POST(self):
        if not self.origine_autorisee():
            self.repondre(403, {"erreur": "interdit"})
            return
        morceaux = self.path.strip("/").split("/")   # ex : api/profil/Jeu
        if len(morceaux) != 3 or morceaux[0] != "api":
            self.repondre(404, {"erreur": "inconnu"})
            return
        _, quoi, valeur = morceaux
        valeur = urllib.parse.unquote(valeur)
        if quoi == "media":
            self.repondre(200, {"ok": touche_media(valeur)})
        elif quoi == "micro" and valeur in ("basculer", "couper", "activer"):
            coupe = micro(valeur)
            self.app.micro_coupe = coupe
            self.app.file_icone.put(("micro", coupe))   # pour mettre à jour le bouton de la fenêtre
            self.repondre(200, {"ok": coupe is not None, "micro_coupe": coupe})
        elif quoi == "profil" and valeur in REGLAGES["profils"]:
            self.app.file_icone.put(("profil", valeur))   # la fenêtre s'en occupe (elle seule touche à l'affichage)
            self.repondre(200, {"ok": True})
        elif quoi == "fenetre" and valeur in ("montrer", "rien") and self.local():
            if valeur == "montrer":
                self.app.file_icone.put("ouvrir")   # une 2e boîte à outils a été lancée : on montre la 1re
            self.repondre(200, {"ok": True})
        elif quoi == "luminosite":
            res = self.app.changer_luminosite(None if valeur == "suivante" else valeur)
            self.repondre(200, {"ok": res is not None, **(res or {})})
        elif quoi == "pc" and valeur in ("veille", "verrouiller", "eteindre", "redemarrer", "ecrans"):
            self.repondre(200, {"ok": True})
            action_pc(valeur)
        else:
            self.repondre(400, {"erreur": "action inconnue"})


@methode
def demarrer_serveur(self):
    ServeurLocal.app = self
    self.dernier_appel_local = 0
    try:
        self.serveur = http.server.ThreadingHTTPServer(("127.0.0.1", PORT_SERVEUR), ServeurLocal)
    except OSError:
        self.serveur = None   # port déjà pris (boîte à outils déjà ouverte ?)
        return
    self.serveur.daemon_threads = True
    threading.Thread(target=self.serveur.serve_forever, daemon=True, name="serveur").start()


@methode
def etat_pour_api(self):
    """Ce que le Stream Deck reçoit quand il demande « comment va le PC ? »."""
    m = getattr(self, "dernieres_mesures", {}) or {}
    return {
        "version": VERSION,
        "cpu_temp": m.get("cpu_temp"), "cpu_usage": m.get("cpu_usage"),
        "gpu": m.get("gpu"), "ram": m.get("ram"), "reseau": getattr(self, "derniere_vitesse", None),
        "jeu": getattr(self, "jeu_actuel", None), "profil": REGLAGES.get("profil_actif"),
        "musique": getattr(self, "titre_musique", None), "micro_coupe": getattr(self, "micro_coupe", None),
        "sons": [],   # (l'ancien plugin Stream Deck attend encore cette clé)
        "profils": list(REGLAGES["profils"]),
        "luminosite": self.etat_luminosite(),
    }


# =============================================================
#  ▶️ LE DÉMARRAGE
#  Tout ce qui est au-dessus ne fait que DÉFINIR des outils.
#  C'est ici que le programme commence vraiment.
# =============================================================

def deja_ouverte():
    """True si une boîte à outils tourne déjà (dans ce cas on lui demande de montrer sa fenêtre)."""
    try:
        action = "rien" if "--cache" in sys.argv else "montrer"
        requete = urllib.request.Request(f"http://127.0.0.1:{PORT_SERVEUR}/api/fenetre/{action}", method="POST")
        urllib.request.urlopen(requete, timeout=2)
        return True
    except urllib.error.HTTPError:
        return True    # elle répond (version plus ancienne) : elle tourne déjà
    except (OSError, ValueError):
        return False   # personne ne répond : on démarre normalement


CLES_INUTILES = {"sons", "pin_telephone", "verrou_minutes", "minutes_entre_prix"}
CLES_INUTILES_DEBUT = ("sortie_", "prix_")


def preparer_reglages():
    """Charge les réglages et remet d'aplomb ce qui vient des anciennes versions."""
    global ACCENT
    charger_reglages()
    for profil in REGLAGES["profils"].values():   # les profils ne touchent plus au son du casque
        profil["volume"] = None
    # Réglages des fonctions retirées en 3.1 (soundboard, téléphone, coffre-fort, alerte prix) : on fait le ménage
    inutiles = [cle for cle in REGLAGES if cle in CLES_INUTILES or cle.startswith(CLES_INUTILES_DEBUT)]
    for cle in inutiles:
        del REGLAGES[cle]
    if inutiles:
        try:
            enregistrer_reglages()
        except OSError:
            pass
    if REGLAGES.get("profil_en_jeu") not in REGLAGES["profils"]:
        REGLAGES["profil_en_jeu"] = next(iter(REGLAGES["profils"]), "")
    ACCENT = COULEURS_ACCENT.get(REGLAGES.get("accent"), CYAN)   # la couleur des boutons choisie dans Réglages
    if REGLAGES.get("demarrage_windows"):   # garde le lancement au démarrage à jour si le fichier a bougé
        try:
            regler_demarrage(True)
        except OSError:
            pass


def revenir_en_arriere(erreur):
    """FILET DE SÉCURITÉ. Si cette version n'arrive pas à démarrer, on remet la précédente
    (la mise à jour en garde toujours une copie) et on la relance. Renvoie True si c'est fait."""
    ici = Path(__file__).resolve()
    secours = DOSSIER_APPLI / (ici.name + ".ancienne")
    try:
        ancienne = re.search(r'^VERSION = "([^"]+)"', secours.read_text(encoding="utf-8"), re.M)
        if not ancienne or ancienne.group(1) == VERSION:
            return False   # pas de copie de secours différente : rien à remettre
        shutil.copy2(ici, DOSSIER_APPLI / (ici.name + ".ratee"))   # on garde la version fautive pour comprendre
        shutil.copy2(secours, ici)
        # On coupe les mises à jour automatiques, sinon l'ancienne version réinstallerait aussitôt la fautive
        reglages = charger_json(FICHIER_REGLAGES, {})
        reglages["maj_auto"] = False
        reglages["retour_arriere"] = {"de": VERSION, "vers": ancienne.group(1), "quand": time.strftime("%Y-%m-%d %H:%M:%S")}
        ecrire_json(FICHIER_REGLAGES, reglages)
        journal(f"RETOUR EN ARRIÈRE : la v{VERSION} n'a pas démarré, v{ancienne.group(1)} remise en place.\n{erreur}")
        try:
            messagebox.showwarning("Boîte à outils", f"La nouvelle version ({VERSION}) n'a pas réussi à démarrer.\n\n"
                                   f"J'ai remis la version d'avant ({ancienne.group(1)}) et coupé les mises à jour automatiques. "
                                   "Rien n'est perdu. Préviens Claude : le détail est dans le journal.")
        except Exception:
            pass
        arguments = [sys.executable, str(ici), "--apres-maj"] + (["--cache"] if "--cache" in sys.argv else [])
        drapeaux = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen(arguments, creationflags=drapeaux, close_fds=True)
        return True
    except Exception:
        journal("Retour en arrière impossible :\n" + __import__("traceback").format_exc())
        return False


if __name__ == "__main__":
    if "--apres-maj" in sys.argv:
        time.sleep(3)   # le temps que l'ancienne version se ferme
    elif deja_ouverte():
        sys.exit(0)
    journal(f"Démarrage v{VERSION} {sys.argv[1:]} depuis {Path(__file__).resolve()}")
    surveiller_plantages()
    noter_demarrage()
    threading.Thread(target=reparer_raccourci, daemon=True).start()
    try:   # range la copie de secours laissée sur le Bureau par les anciennes versions
        vieille = Path(__file__).resolve().with_name(Path(__file__).name + ".ancienne")
        if vieille.exists():
            DOSSIER_APPLI.mkdir(exist_ok=True)
            os.replace(vieille, DOSSIER_APPLI / vieille.name)
    except OSError:
        pass
    try:
        preparer_reglages()
        try:   # pour que Windows montre le logo de l'appli (et pas la plume Python) dans la barre des tâches
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Crz.BoiteAOutils")
        except (AttributeError, OSError):
            pass
        racine = tk.Tk()
        racine.report_callback_exception = lambda *e: journal("Erreur : " + "".join(__import__("traceback").format_exception(*e)))
        BoiteAOutils(racine, cache="--cache" in sys.argv)
        racine.mainloop()   # la fenêtre reste ouverte et attend tes clics
    except Exception:
        erreur = __import__("traceback").format_exc()
        journal("Plantage au démarrage :\n" + erreur)
        if revenir_en_arriere(erreur):
            noter_arret_propre()
            os._exit(1)   # on s'arrête net : l'ancienne version prend le relais
        raise
    noter_arret_propre()
    journal("Fermeture")
