"""
INTERFACE DE VISUALISATION ENERGIE MICRO-RESEAU [V3 - synoptique]

Présentation « bleu de calque » : un schéma unifilaire du nœud, avec les
producteurs à gauche, le nœud et son anneau de couverture au centre, les
consommateurs à droite, et des flux animés sur les liaisons actives.
Les courbes 24 h sont dessinées en bas.

Dépendance : pip install pillow  (rendu anti-crénelé des icônes et de
l'anneau).

Même logique réseau et même bilan que les versions précédentes :
     monServeur.EnvoyerMessage("127.0.0.1", "NOM_DU_CHAMP", valeur)
     TCP, port 12345, format "NOM_DU_CHAMP|valeur"
"""

import json
import math
import queue
import re
import socket
import threading
import tkinter as tk
import tkinter.font as tkfont

from PIL import Image, ImageDraw, ImageTk

#
# =============================================================================
# CONFIGURATION ET PALETTE
#
# =============================================================================

HOST, PORT = "127.0.0.1", 12345
SUPERFICIE_HA = 20.0

BG = "#0E2A47"        # bleu de calque
GRID_FIN = "#12304F"
GRID_FORT = "#173B61"
GRID_Y = "#24507D"
PANEL = "#12335A"
LINE = "#3C6A9A"
BUS = "#9CC3E8"
TXT = "#EAF3FC"
MUTED = "#8FB3D6"
CONSO = "#FF9A57"
PROD = "#4FD1F5"
SURPLUS = "#8BE3A5"
STOCK = "#B9A6FF"

S = "scene"
FAM = "Helvetica"

# (clé, nom, unité, couleur)
PRODUCTEURS = [
     ("PV", "Photovoltaïque", "× 150 kW", "#FFC857"),
     ("EOLIEN", "Éolien", "× 150 kW", "#4FD1F5"),
     ("PAC", "Pile à combustible", "× 100 kW", "#8BE3A5"),
     ("CENTRALE", "Centrale", "× 50 kW", "#C9D6E4"),
     ("BATTERIE", "Batterie", "× 200 kWh", "#B9A6FF"),
]

# (clé, nom, champ du nombre, pluriel, couleur)
CONSOMMATEURS = [
     ("PARTICULIER", "Foyers", "NB_FOYER", "foyers", "#FF9A57"),
     ("COMMERCE", "Commerces", "NB_COMMERCE", "commerces", "#FF7A7A"),
     ("CLINIQUE", "Hôpitaux", "NB_CLINIQUE", "hôpitaux", "#F58BD0"),
]

CHAMPS_M2 = (
     [f"{c[0]}_M2" for c in CONSOMMATEURS] + [f"{p[0]}_M2" for p in
PRODUCTEURS]
)
CHAMPS_BILAN = {
     "NB_FOYER", "NB_COMMERCE", "NB_CLINIQUE", "NB_UNITE_PV",
"NB_UNITE_EOLIEN",
     "NB_UNITE_PAC", "NB_UNITE_CENTRALE", "NB_UNITE_BATTERIE",
}
CHAMPS = (
     {"NOM_NOEUD", "SURFACE_HA", "SURCONSO_JOUR", "SURPROD_JOUR",
      "BAR_CONSOMMATEUR_COUVERTURE", "BESOIN_CONSOMMATEUR_kWh"}
     | CHAMPS_BILAN | set(CHAMPS_M2)
     | {f"BESOIN_{c[0]}_kWh" for c in CONSOMMATEURS}
     | {f"PRODUCTION_{p[0]}_kWh" for p in PRODUCTEURS}
     | {f"BAR_{p[0]}_PERCENT" for p in PRODUCTEURS}
)


def F(taille, graisse="normal"):
     return (FAM, taille, graisse)


def choisir_police():
     dispo = set(tkfont.families())
     for nom in ("Bahnschrift", "Segoe UI Semibold", "Segoe UI",
                 "Helvetica Neue", "DejaVu Sans"):
         if nom in dispo:
             return nom
     return "Helvetica"


#
# =============================================================================
# PROFILS HORAIRES ET BILAN ENERGETIQUE (identique aux versions précédentes)
#
# =============================================================================

CONSOMMATION_FOYER = [
     0.4, 0.6, 0.4, 0.4, 0.6, 2.0, 2.4, 2.6, 0.6, 0.64, 0.6, 0.6,
     1.8, 1.4, 0.6, 0.6, 0.6, 2.0, 3.0, 3.2, 3.0, 1.0, 0.6, 0.52
]
CONSOMMATION_CLINIQUE = [85.0] * 24
CONSOMMATION_COMMERCE = [
     6.38, 6.6, 6.38, 6.6, 6.38, 6.6, 8.8, 11.0, 13.2, 16.5, 16.72, 16.28,
     16.72, 16.28, 16.94, 16.28, 16.72, 16.5, 16.72, 16.28, 11.0, 6.38,
6.6, 6.38
]
PRODUCTION_PV = [
     0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 5.4, 10.8, 27.0, 54.0, 81.0, 108.0,
     135.0, 135.0, 108.0, 81.0, 54.0, 27.0, 10.8, 5.4, 0.0, 0.0, 0.0, 0.0
]
PRODUCTION_EOLIEN = [
     18.0, 24.0, 30.0, 24.0, 18.0, 24.0, 36.0, 48.0, 60.0, 72.0, 60.0, 48.0,
     42.0, 54.0, 66.0, 78.0, 72.0, 60.0, 48.0, 36.0, 30.0, 24.0, 18.0, 12.0
]
PRODUCTION_PAC = [60.0] * 24
PRODUCTION_CENTRALE = [50.0] * 24

CAPACITE_BATTERIE_KWH = 500.0
SOC_INITIAL = 50.0


class Bilan:
     """Nombre d'éléments connectés au nœud et bilan énergétique sur 24
h."""

     def __init__(self):
         self.reset()

     def reset(self):
         self.nb_foyer = self.nb_magasin = self.nb_hopital = 0
         self.nb_pv = self.nb_eolien = self.nb_pac = 0
         self.nb_centrale = self.nb_batterie = 0

         self.conso_total = [0.0] * 24
         self.prod_total = [0.0] * 24
         self.prod_batterie = [0.0] * 24
         self.surprod = [0.0] * 24
         self.surconso = [0.0] * 24
         self.soc = [0.0] * 25
         self.surprod_kwh = 0.0
         self.surconso_kwh = 0.0

     def calculer(self):
         self.soc[0] = SOC_INITIAL

         for i in range(24):
             conso = (
                 self.nb_foyer * CONSOMMATION_FOYER[i]
                 + self.nb_magasin * CONSOMMATION_COMMERCE[i]
                 + self.nb_hopital * CONSOMMATION_CLINIQUE[i]
             )
             self.conso_total[i] = conso

             prod = (
                 self.nb_eolien * PRODUCTION_EOLIEN[i]
                 + self.nb_pv * PRODUCTION_PV[i]
                 + self.nb_pac * PRODUCTION_PAC[i]
                 + self.nb_centrale * PRODUCTION_CENTRALE[i]
             )
             self.prod_total[i] = prod

             ecart = prod - conso
             if ecart == 0:
                 self.surconso[i] = 0.0
                 self.surprod[i] = 0.0
             elif ecart > 0:
                 self.surconso[i] = 0.0
                 self.surprod[i] = ecart
             else:
                 self.surconso[i] = -ecart
                 self.surprod[i] = 0.0

             if self.nb_batterie == 0:
                 self.prod_batterie[i] = 0.0
                 self.soc[i] = 0.0
             else:
                 if self.surconso[i] > 0 and self.soc[i] != 0:
                     self.prod_batterie[i] = -self.surconso[i]
                     self.prod_total[i] += self.surconso[i]
                     self.surconso[i] = 0.0
                 elif self.surprod[i] > 0 and self.soc[i] != 100:
                     self.prod_batterie[i] = self.surprod[i]
                     self.surprod[i] = 0.0
                 else:
                     self.prod_batterie[i] = 0.0

             if self.nb_batterie != 0:
                 suivant = self.soc[i] + 100.0 * (
                     self.prod_batterie[i] / (self.nb_batterie *
CAPACITE_BATTERIE_KWH)
                 )
                 self.soc[i + 1] = min(100.0, max(0.0, suivant))
             else:
                 self.soc[i + 1] = 0.0

         self.surprod_kwh = sum(self.surprod)
         self.surconso_kwh = sum(self.surconso)


#
# =============================================================================
# OUTILS DE DESSIN
#
# =============================================================================

def melange(a, b, t):
     """Couleur intermédiaire entre a et b (t = 0 : a, t = 1 : b)."""
     ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
     cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
     return "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in
zip(ca, cb))


def echelle(vmax):
     """Maximum d'axe = 4 graduations « rondes »."""
     if vmax <= 0:
         return 1.0
     brut = vmax / 4
     e = 10 ** math.floor(math.log10(brut))
     for m in (1, 2, 2.5, 5, 10):
         if brut <= m * e:
             return 4 * m * e
     return 4 * 10 * e


def chanfrein(c, x1, y1, x2, y2, d=8, **kw):
     """Rectangle aux coins coupés, comme un cartouche de plan."""
     return c.create_polygon(
         x1 + d, y1, x2 - d, y1, x2, y1 + d, x2, y2 - d,
         x2 - d, y2, x1 + d, y2, x1, y2 - d, x1, y1 + d,
         tags=S, **kw
     )


def dessiner_icone(c, nom, x, y, s, col):
     """Pictogramme au trait, dans une boîte de 48 x 48 mise à l'échelle
s."""

     def p(*v):
         return [(x if i % 2 == 0 else y) + a * s for i, a in enumerate(v)]

     def ligne(*v, w=2):
         c.create_line(*p(*v), fill=col, width=w, capstyle="round", tags=S)

     def poly(*v, fill="", **k):
         c.create_polygon(*p(*v), outline=col, fill=fill, width=2,
                          joinstyle="round", tags=S, **k)

     def ovale(*v, fill=""):
         c.create_oval(*p(*v), outline=col, fill=fill, width=2, tags=S)

     def rect(*v, fill=""):
         c.create_rectangle(*p(*v), outline=col, fill=fill, width=2, tags=S)

     if nom == "pv":
         ovale(27, 6, 37, 16)
         for a in range(0, 360, 45):
             r = math.radians(a)
             ligne(32 + 8 * math.cos(r), 11 + 8 * math.sin(r),
                   32 + 11 * math.cos(r), 11 + 11 * math.sin(r), w=1.5)
         poly(12, 24, 34, 24, 40, 36, 6, 36)
         ligne(17.5, 24, 14, 36, w=1.5)
         ligne(23, 24, 23, 36, w=1.5)
         ligne(28.5, 24, 32, 36, w=1.5)
         ligne(9, 30, 37, 30, w=1.5)
         ligne(23, 36, 23, 42)
         ligne(16, 42, 30, 42)
     elif nom == "eolien":
         poly(22.5, 25, 25.5, 25, 27, 43, 21, 43)
         for a in (-90, 30, 150):
             r = math.radians(a)
             ligne(24, 22, 24 + 15 * math.cos(r), 22 + 15 * math.sin(r),
w=3)
         ovale(21, 19, 27, 25, fill=PANEL)
     elif nom == "pac":
         goutte = [24, 5]
         for i in range(21):
             a = math.radians(27.5 - i * 11.75)
             goutte += [24 + 12 * math.cos(a), 31 - 12 * math.sin(a)]
         poly(*goutte)
         ligne(17, 26, 17, 36)
         ligne(23.5, 26, 23.5, 36)
         ligne(17, 31, 23.5, 31)
         ligne(26.5, 30.5, 30.5, 30.5, 30.5, 33.2, 26.5, 33.2, 26.5, 36,
30.5, 36, w=1.5)
     elif nom == "centrale":
         ovale(16, 4, 24, 11)
         ovale(22, 2, 31, 10)
         poly(13, 42, 18, 30, 18, 22, 16, 15, 32, 15, 30, 22, 30, 30,
35, 42)
         ligne(10, 42, 38, 42)
     elif nom == "batterie":
         rect(7, 16, 37, 36)
         rect(37, 22, 41, 30, fill=col)
         rect(11, 20, 17, 32, fill=col)
         rect(19, 20, 25, 32, fill=col)
         rect(27, 20, 33, 32)
     elif nom == "particulier":
         poly(7, 25, 24, 10, 41, 25)
         rect(12, 25, 36, 40)
         rect(21, 31, 27, 40)
         rect(14, 29, 19, 34)
         rect(29, 29, 34, 34)
         ligne(34, 17, 34, 12)
     elif nom == "commerce":
         poly(8, 14, 40, 14, 43, 24, 5, 24)
         ligne(16, 14, 14.5, 24, w=1.5)
         ligne(24, 14, 24, 24, w=1.5)
         ligne(32, 14, 33.5, 24, w=1.5)
         rect(10, 24, 38, 40)
         rect(20, 29, 28, 40)
     elif nom == "clinique":
         rect(10, 11, 38, 40)
         poly(21, 17, 27, 17, 27, 21, 31, 21, 31, 27, 27, 27,
              27, 31, 21, 31, 21, 27, 17, 27, 17, 21, 21, 21, fill=col)
         rect(21, 33, 27, 40)


#
# =============================================================================
# RENDU ANTI-CRENELE (Pillow)
#
# =============================================================================

class ToileIA:
     """Reprend les méthodes de Canvas utilisées par dessiner_icone, en
sur-échantillonnant."""

     def __init__(self, px, pad=3, ss=6):
         self.ss, self.pad, self.k = ss, pad, px / 48
         self.n = px + 2 * pad
         self.img = Image.new("RGBA", (self.n * ss, self.n * ss), (0, 0,
0, 0))
         self.d = ImageDraw.Draw(self.img)

     def _pts(self, v):
         return [(v[i] * self.ss, v[i + 1] * self.ss) for i in range(0,
len(v), 2)]

     def _w(self, width):
         return max(1, round(width * self.k * self.ss))

     @staticmethod
     def _lisse(pts, n=4):
         for _ in range(n):
             nouv = []
             for i in range(len(pts)):
                 (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % len(pts)]
                 nouv += [(0.75 * x1 + 0.25 * x2, 0.75 * y1 + 0.25 * y2),
                          (0.25 * x1 + 0.75 * x2, 0.25 * y1 + 0.75 * y2)]
             pts = nouv
         return pts

     def _trait(self, pts, couleur, width):
         w = self._w(width)
         self.d.line(pts, fill=couleur, width=w, joint="curve")
         r = w / 2
         for x, y in pts:
             self.d.ellipse([x - r, y - r, x + r, y + r], fill=couleur)

     def create_line(self, *v, fill="#FFFFFF", width=1, **_):
         self._trait(self._pts(v), fill, width)

     def create_polygon(self, *v, fill="", outline="", width=1,
smooth=False, **_):
         pts = self._pts(v)
         if smooth:
             pts = self._lisse(pts)
         if fill:
             self.d.polygon(pts, fill=fill)
         if outline:
             self._trait(pts + [pts[0]], outline, width)

     def create_oval(self, x1, y1, x2, y2, fill="", outline="", width=1,
**_):
         s = self.ss
         box = [x1 * s, y1 * s, x2 * s, y2 * s]
         if fill:
             self.d.ellipse(box, fill=fill)
         if outline:
             w = width * self.k * s
             h = w / 2
             self.d.ellipse([box[0] - h, box[1] - h, box[2] + h, box[3]
+ h],
                            outline=outline, width=max(1, round(w)))

     def create_rectangle(self, x1, y1, x2, y2, fill="", outline="",
width=1, **_):
         s = self.ss
         box = [x1 * s, y1 * s, x2 * s, y2 * s]
         r = 1.2 * self.k * s
         if fill:
             self.d.rounded_rectangle(box, radius=r, fill=fill)
         if outline:
             w = width * self.k * s
             h = w / 2
             self.d.rounded_rectangle([box[0] - h, box[1] - h, box[2] +
h, box[3] + h],
                                      radius=r + h, outline=outline,
width=max(1, round(w)))

     def rendu(self):
         return self.img.resize((self.n, self.n), Image.LANCZOS)


def rendre_anneau(segments, r1, r2, pad=24, ss=4):
     """Anneau de couverture : un secteur par source, graduations tous
les 5 %."""
     n = int(2 * (r2 + pad))
     c0 = n * ss / 2
     img = Image.new("RGBA", (n * ss, n * ss), (0, 0, 0, 0))
     d = ImageDraw.Draw(img)

     def boite(r):
         return [c0 - r * ss, c0 - r * ss, c0 + r * ss, c0 + r * ss]

     d.ellipse(boite(r2), fill=GRID_Y)
     for debut, fin, col, *_ in segments:
         if fin - debut > 1.6:
             d.pieslice(boite(r2), 270 + debut + 0.8, 270 + fin - 0.8,
fill=col)
     d.ellipse(boite(r1), fill=PANEL)
     d.ellipse(boite(r1 - 9), outline=GRID_Y, width=ss)
     d.ellipse(boite(r2 + 4), outline=LINE, width=ss)
     for i in range(0, 100, 5):
         a = math.radians(270 + i * 3.6)
         longueur = 10 if i % 25 == 0 else (7 if i % 10 == 0 else 4)
         ra, rb = (r2 + 8) * ss, (r2 + 8 + longueur) * ss
         d.line([(c0 + ra * math.cos(a), c0 + ra * math.sin(a)),
                 (c0 + rb * math.cos(a), c0 + rb * math.sin(a))],
                fill=BUS if i % 25 == 0 else LINE, width=round(ss * 1.5))
     return img.resize((n, n), Image.LANCZOS)


#
# =============================================================================
# RECEPTION RESEAU (identique aux versions précédentes)
#
# =============================================================================

def decoder(data: bytes) -> str:
     contenu = data.rstrip(b"\x00")
     if b"\x00" in contenu:
         try:
             return contenu.decode("utf-16-le").strip("\x00")
         except UnicodeDecodeError:
             pass
     return data.decode("utf-8", errors="replace").strip("\x00")


def parse_message(texte: str):
     texte = texte.strip()
     if not texte:
         return None

     if texte.startswith("{"):
         try:
             d = json.loads(texte)
             if isinstance(d, dict) and "champ" in d and "valeur" in d:
                 return str(d["champ"]), d["valeur"]
         except (json.JSONDecodeError, TypeError, ValueError):
             return None

     if "|" in texte:
         champ, valeur = texte.split("|", 1)
         champ = champ.strip()
         return (champ, valeur.strip()) if champ else None

     m = re.match(r"^([A-Za-z0-9_]+)\s*[=;:,\s]\s*(.*)$", texte)
     return (m.group(1), m.group(2).strip()) if m else None


def _empiler(q, data: bytes):
     texte = decoder(data)
     for ligne in texte.splitlines() or [texte]:
         message = parse_message(ligne)
         if message is not None:
             q.put(message)
         elif ligne.strip():
             q.put(("__ILLISIBLE__", repr(ligne[:60])))


def serveur_udp(q):
     sock = None
     try:
         sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
         sock.bind((HOST, PORT))
         q.put(("__UDP__", f"écoute {HOST}:{PORT}"))
         while True:
             data, _ = sock.recvfrom(65535)
             _empiler(q, data)
     except OSError as erreur:
         q.put(("__UDP__", f"ERREUR ({erreur})"))
     finally:
         if sock is not None:
             sock.close()


def serveur_tcp(q):
     sock = None
     try:
         sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
         sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
         sock.bind((HOST, PORT))
         sock.listen()
         q.put(("__TCP__", f"écoute {HOST}:{PORT}"))
         while True:
             conn, adresse = sock.accept()
             threading.Thread(
                 target=_traiter_client_tcp, args=(conn, q, adresse),
daemon=True
             ).start()
     except OSError as erreur:
         q.put(("__TCP__", f"ERREUR ({erreur})"))
     finally:
         if sock is not None:
             sock.close()


def _traiter_client_tcp(conn, q, adresse):
     with conn:
         tampon = bytearray()
         try:
             while True:
                 data = conn.recv(4096)
                 if not data:
                     break
                 tampon.extend(data)
             if tampon:
                 _empiler(q, bytes(tampon))
             else:
                 q.put(("__TCP__", f"connexion vide depuis {adresse[0]}"))
         except OSError as erreur:
             q.put(("__TCP__", f"Erreur client {adresse[0]} : {erreur}"))


#
# =============================================================================
# INTERFACE
#
# =============================================================================

class Interface(tk.Tk):
     def __init__(self):
         global FAM
         super().__init__()
         FAM = choisir_police()

         self.title("Micro-réseau : synoptique")
         self.geometry("1440x900")
         self.minsize(1200, 800)
         self.configure(bg=BG)

         self.f_leg = tkfont.Font(family=FAM, size=10)
         self.f_nom = tkfont.Font(family=FAM, size=15, weight="bold")

         self.vals = {}
         self.q = queue.Queue()
         self.etat = {"udp": "démarrage…", "tcp": "démarrage…"}
         self.nb_recus = 0
         self.dernier = "aucun"
         self.bilan = Bilan()
         self.flux = []
         self.imgs = {}
         self._anneau = (None, None)
         self.phase = 0
         self._job = None

         self._construire()
         self._reset()

         threading.Thread(target=serveur_udp, args=(self.q,),
daemon=True).start()
         threading.Thread(target=serveur_tcp, args=(self.q,),
daemon=True).start()

         self._maj_statut()
         self.after(100, self._poll)
         self.after(50, self._anim)
         self.protocol("WM_DELETE_WINDOW", self._fermer)

     # ------------------------------------------------------------ construction

     def _bouton(self, parent, texte, commande, fond):
         return tk.Button(
             parent, text=texte, command=commande, bg=fond, fg=TXT,
             activebackground=LINE, activeforeground=TXT, relief="flat",
bd=0,
             padx=16, pady=7, font=F(11), cursor="hand2",
         )

     def _construire(self):
         tete = tk.Frame(self, bg=BG)
         tete.pack(fill="x", padx=28, pady=(16, 4))
         bloc = tk.Frame(tete, bg=BG)
         bloc.pack(side="left")
         tk.Label(bloc, text="Micro-réseau", bg=BG, fg=TXT,
                  font=F(21, "bold")).pack(anchor="w")
         tk.Label(bloc, text="Synoptique du nœud et bilan sur 24 h", bg=BG,
                  fg=MUTED, font=F(11)).pack(anchor="w")
         self._bouton(tete, "Quitter", self._fermer,
LINE).pack(side="right")
         self._bouton(tete, "Réinitialiser", self._reset,
PANEL).pack(side="right", padx=8)

         pied = tk.Frame(self, bg=BG)
         pied.pack(side="bottom", fill="x", padx=28, pady=(0, 10))
         self.lbl_tcp = tk.Label(pied, bg=BG, font=F(10))
         self.lbl_udp = tk.Label(pied, bg=BG, font=F(10))
         self.lbl_dernier = tk.Label(pied, bg=BG, fg=MUTED, font=F(10))
         self.lbl_tcp.pack(side="left")
         self.lbl_udp.pack(side="left", padx=18)
         self.lbl_dernier.pack(side="left")

         self.cv = tk.Canvas(self, bg=BG, highlightthickness=0)
         self.cv.pack(fill="both", expand=True)
         self.cv.bind("<Configure>", self._cfg)

     def _cfg(self, _evt):
         if self._job:
             self.after_cancel(self._job)
         self._job = self.after(60, self._tout_redessiner)

     def _tout_redessiner(self):
         self._job = None
         self._fond()
         self._dessiner()

     def _fond(self):
         c = self.cv
         c.delete("grid")
         w, h = c.winfo_width(), c.winfo_height()
         for x in range(0, w, 24):
             c.create_line(x, 0, x, h, fill=GRID_FORT if x % 120 == 0
else GRID_FIN, tags="grid")
         for y in range(0, h, 24):
             c.create_line(0, y, w, y, fill=GRID_FORT if y % 120 == 0
else GRID_FIN, tags="grid")
         c.tag_lower("grid")

     # --------------------------------------------------------------- dessin

     def _t(self, x, y, texte, taille, graisse, couleur, ancre="center"):
         return self.cv.create_text(
             x, y, text=texte, font=F(taille, graisse), fill=couleur,
             anchor=ancre, tags=S,
         )

     def _n(self, cle):
         return self._nombre(self.vals.get(cle, "0")) or 0.0

     def _conduits(self, segments, ep):
         """Conduits épais et creux, avec flux coloré : (points,
couleur, actif)."""
         c = self.cv
         for pts, _c, _a in segments:
             c.create_line(*pts, fill=LINE, width=ep, tags=S)
         for pts, _c, _a in segments:
             c.create_line(*pts, fill=PANEL, width=ep - 4, tags=S)
         for pts, col, actif in segments:
             if actif:
                 i = c.create_line(*pts, fill=col, width=ep - 4,
dash=(10, 8), tags=S)
                 self.flux.append(i)

     def _icone_img(self, nom, col, px):
         cle = (nom, col, px)
         if cle not in self.imgs:
             pad = 3
             toile = ToileIA(px, pad)
             dessiner_icone(toile, nom, pad, pad, px / 48, col)
             self.imgs[cle] = ImageTk.PhotoImage(toile.rendu())
         return self.imgs[cle]

     def _anneau_img(self, segments, r1, r2):
         cle = (tuple((round(a, 1), round(b, 1), col) for a, b, col, _
in segments), r1, r2)
         if self._anneau[0] != cle:
             self._anneau = (cle,
ImageTk.PhotoImage(rendre_anneau(segments, r1, r2)))
         return self._anneau[1]

     def _bloc(self, x, y, w, h, icone, titre, sous, surf, valeur,
couleur, pct=None):
         c = self.cv
         chanfrein(c, x, y, x + w, y + h, 12, fill=PANEL, outline=LINE,
width=1.5)
         c.create_rectangle(x, y + 12, x + 5, y + h - 12, fill=couleur,
outline="", tags=S)
         px = int(h - 30)
         c.create_image(x + 13, y + (h - px) / 2 - 3,
image=self._icone_img(icone, couleur, px),
                        anchor="nw", tags=S)
         tx = x + 16 + px + 14
         self._t(tx, y + h * 0.24, titre, 14, "bold", TXT, "w")
         self._t(tx, y + h * 0.50, sous, 11, "normal", MUTED, "w")
         self._t(x + w - 16, y + h * 0.50, valeur, 16, "bold", TXT, "e")
         self._t(tx, y + h * 0.72, surf, 11, "normal", MUTED, "w")
         if pct is not None:
             self._t(x + w - 16, y + h * 0.24, f"{pct:.0f} %", 14,
"bold", couleur, "e")
             c.create_rectangle(tx, y + h - 15, x + w - 16, y + h - 9,
                                fill=GRID_Y, outline="", tags=S)
             lg = (x + w - 16 - tx) * max(0.0, min(100.0, pct)) / 100.0
             if lg > 0:
                 c.create_rectangle(tx, y + h - 15, tx + lg, y + h - 9,
                                    fill=couleur, outline="", tags=S)

     def _dessiner(self):
         c = self.cv
         W, H = c.winfo_width(), c.winfo_height()
         if W < 400 or H < 300:
             return
         c.delete(S)
         self.flux = []

         zh = int(H * 0.64)
         marge = 28
         bw = min(380, int(W * 0.255))
         bh = min(104, (zh - 16 - 40) // 5)
         gap = (zh - 16 - 5 * bh) / 4
         cx, cy = W / 2, zh / 2
         R = min(112, zh * 0.22)
         r1, r2 = R - 14, R + 14
         xl_bus = marge + bw + 60
         xr_bus = W - marge - bw - 60
         xh_l, xh_r = cx - R - 40, cx + R + 40

         # ---- producteurs : liaisons épaisses
         ep = 12
         ys_p = [8 + i * (bh + gap) + bh / 2 for i in range(5)]
         prod_actif = False
         segments = [([xl_bus, ys_p[0] - ep / 2, xl_bus, ys_p[-1] + ep /
2], BUS, False)]
         for yi, (cle, nom, unite, col) in zip(ys_p, PRODUCTEURS):
             actif = self._n(f"PRODUCTION_{cle}_kWh") > 0
             prod_actif = prod_actif or actif
             segments.append(([marge + bw, yi, xl_bus, yi], col, actif))
         segments.append(([xl_bus, cy, xh_l, cy], TXT, prod_actif))
         self._conduits(segments, ep)
         for yi in ys_p:
             c.create_oval(xl_bus - 7, yi - 7, xl_bus + 7, yi + 7, fill=BUS,
                           outline=PANEL, width=2, tags=S)
         for yi, (cle, nom, unite, col) in zip(ys_p, PRODUCTEURS):
             self._bloc(
                 marge, yi - bh / 2, bw, bh, cle.lower(), nom,
                 f"{self.vals.get(f'NB_UNITE_{cle}', '0')} {unite}",
                 f"{self.vals.get(f'{cle}_M2', '0')} m²",
                 f"{self.vals.get(f'PRODUCTION_{cle}_kWh', '0')} kWh", col,
                 pct=self._n(f"BAR_{cle}_PERCENT"),
             )

         # ---- consommateurs : liaisons épaisses
         pas = bh + 28
         ys = [cy - pas, cy, cy + pas]
         xc = W - marge - bw
         conso_actif = False
         segments = [([xr_bus, ys[0] - ep / 2, xr_bus, ys[-1] + ep / 2],
BUS, False)]
         blocs = []
         for yc, (cle, nom, champ_nb, pluriel, col) in zip(ys,
CONSOMMATEURS):
             actif = self._n(f"BESOIN_{cle}_kWh") > 0
             conso_actif = conso_actif or actif
             segments.append(([xr_bus, yc, xc, yc], col, actif))
             blocs.append((yc, cle, nom, champ_nb, pluriel, col))
         segments.append(([xh_r, cy, xr_bus, cy], CONSO, conso_actif))
         self._conduits(segments, ep)
         for yc in ys:
             c.create_oval(xr_bus - 7, yc - 7, xr_bus + 7, yc + 7, fill=BUS,
                           outline=PANEL, width=2, tags=S)
         for yc, cle, nom, champ_nb, pluriel, col in blocs:
             self._bloc(
                 xc, yc - bh / 2, bw, bh, cle.lower(), nom,
                 f"{self.vals.get(champ_nb, '0')} {pluriel}",
                 f"{self.vals.get(f'{cle}_M2', '0')} m²",
                 f"{self.vals.get(f'BESOIN_{cle}_kWh', '0')} kWh", col,
             )

         # ---- nœud : anneau de couverture
         parts = [max(0.0, self._n(f"BAR_{p[0]}_PERCENT")) for p in
PRODUCTEURS]
         total = sum(parts)
         k = 100.0 / total if total > 100 else 1.0
         segs, deg = [], 0.0
         for part, p in zip(parts, PRODUCTEURS):
             ang = part * k * 3.6
             if ang >= 1.5:
                 segs.append((deg, deg + ang, p[3], part * k))
             deg += ang
         c.create_image(cx, cy, image=self._anneau_img(segs, r1, r2),
tags=S)
         for debut, fin, col, pc in segs:
             if fin - debut >= 25:
                 th = math.radians((debut + fin) / 2)
                 self._t(cx + R * math.sin(th), cy - R * math.cos(th),
                         f"{pc:.0f}", 9, "bold", BG)

         couv = self._n("BAR_CONSOMMATEUR_COUVERTURE")
         ok = couv >= 100
         self._t(cx, cy - 12, f"{couv:.0f} %", 34, "bold", TXT)
         self._t(cx, cy + 26, "Besoin couvert" if ok else "Besoin non couvert",
                 11, "bold", SURPLUS if ok else CONSO)

         nom_noeud = self.vals.get("NOM_NOEUD", "")
         pw = max(240, self.f_nom.measure(nom_noeud) + 70)
         chanfrein(c, cx - pw / 2, cy - R - 70, cx + pw / 2, cy - R - 38, 8,
                   fill=PANEL, outline=BUS, width=1.5)
         self._t(cx, cy - R - 54, nom_noeud, 15, "bold", TXT)

         # ---- indicateurs du nœud
         ky = cy + R + 50
         dx = min(170, (xr_bus - xl_bus) / 3.2)
         for dec, lib, cle, col in (
             (-dx, "Besoin total", "BESOIN_CONSOMMATEUR_kWh", TXT),
             (0, "Surconso / jour", "SURCONSO_JOUR", CONSO),
             (dx, "Surprod / jour", "SURPROD_JOUR", SURPLUS),
         ):
             self._t(cx + dec, ky, lib, 10, "normal", MUTED)
             self._t(cx + dec, ky + 20, f"{self.vals.get(cle, '0')} kWh",
                     15, "bold", col)

         sm = sum(self._n(m) for m in CHAMPS_M2)
         pct_s = min(100.0, 100.0 * sm / (SUPERFICIE_HA * 10_000))
         by = ky + 52
         lb = min(300, xr_bus - xl_bus - 40)
         self._t(cx, by, f"Surface couverte : {pct_s:.0f} % de "
                 f"{SUPERFICIE_HA:g} ha",
                 10, "normal", MUTED)
         c.create_rectangle(cx - lb / 2, by + 12, cx + lb / 2, by + 17,
                            fill=GRID_Y, outline="", tags=S)
         if pct_s > 0:
             c.create_rectangle(cx - lb / 2, by + 12, cx - lb / 2 + lb *
pct_s / 100,
                                by + 17, fill=PROD, outline="", tags=S)

         # ---- courbes 24 h
         gy = zh + 6
         gh = H - gy - 8
         gw = W - 2 * marge
         w1 = int(gw * 0.64)
         w2 = gw - w1 - 14
         self._graph_puissance(marge, gy, w1, gh)
         self._graph_soc(marge + w1 + 14, gy, w2, gh)

     # --------------------------------------------------------------- courbes

     def _cadre(self, x, y, w, h, titre, icone=None):
         c = self.cv
         chanfrein(c, x, y, x + w, y + h, 12, fill=PANEL, outline=BUS,
width=3)
         chanfrein(c, x + 7, y + 7, x + w - 7, y + h - 7, 8, fill="",
outline=GRID_Y, width=1)
         tx = x + 20
         if icone:
             nom, col = icone
             c.create_image(tx - 3, y + 8, image=self._icone_img(nom,
col, 32),
                            anchor="nw", tags=S)
             tx += 32 + 10
         self._t(tx, y + 27, titre, 14, "bold", TXT, "w")
         c.create_line(x + 20, y + 48, x + w - 20, y + 48, fill=GRID_Y,
width=2, tags=S)
         return x + 60, y + 62, w - 60 - 26, h - 62 - 36

     def _axes(self, px, py, pw, ph, ymax):
         c = self.cv
         for i in range(5):
             yy = py + ph - i * ph / 4
             kw = {"dash": (2, 4)} if i else {}
             c.create_line(px, yy, px + pw, yy, fill=GRID_Y, tags=S, **kw)
             self._t(px - 10, yy, f"{ymax * i / 4:g}", 9, "normal",
MUTED, "e")
         pas = 1 if pw > 520 else 2
         for i in range(24):
             if i % pas == 0 or i == 23:
                 self._t(px + i * pw / 23, py + ph + 16, str(i + 1), 9,
"normal", MUTED)

     def _serie(self, px, py, pw, ph, ymax, vals, col, aire=None, lw=3):
         pts = []
         for i, v in enumerate(vals):
             pts += [px + i * pw / 23, py + ph - min(v, ymax) / ymax * ph]
         if aire:
             self.cv.create_polygon(px, py + ph, *pts, px + pw, py + ph,
                                    fill=aire, outline="", tags=S)
         self.cv.create_line(*pts, fill=col, width=lw, joinstyle="round",
                             capstyle="round", tags=S)

     def _graph_puissance(self, x, y, w, h):
         b = self.bilan
         px, py, pw, ph = self._cadre(x, y, w, h, "Puissance sur 24 h [kW]")
         ymax = echelle(max(max(b.conso_total), max(b.prod_total)))
         self._axes(px, py, pw, ph, ymax)
         self._serie(px, py, pw, ph, ymax, b.surprod, SURPLUS,
                     aire=melange(PANEL, SURPLUS, 0.25), lw=2)
         self._serie(px, py, pw, ph, ymax, b.conso_total, CONSO)
         self._serie(px, py, pw, ph, ymax, b.prod_total, PROD)

         xe = x + w - 18
         for col, txt in ((SURPLUS, "Surproduction"), (PROD, "Production"),
                          (CONSO, "Consommation")):
             tw = self.f_leg.measure(txt)
             self._t(xe, y + 27, txt, 10, "normal", MUTED, "e")
             self.cv.create_line(xe - tw - 28, y + 27, xe - tw - 8, y +
27, fill=col,
                                 width=3, capstyle="round", tags=S)
             xe -= tw + 46

     def _graph_soc(self, x, y, w, h):
         px, py, pw, ph = self._cadre(
             x, y, w, h, "Charge de la batterie [%]",
                                           icone=("batterie", STOCK))
         self._axes(px, py, pw, ph, 100)
         self._serie(px, py, pw, ph, 100, self.bilan.soc[:24], STOCK,
                     aire=melange(PANEL, STOCK, 0.25))

    # ------------------------------------------------------ animation / état

     def _anim(self):
         self.phase += 2
         decalage = (-self.phase) % 18
         for i in self.flux:
             self.cv.itemconfigure(i, dashoffset=decalage)
         self.after(50, self._anim)

     def _maj_statut(self):
         for lbl, nom, cle in ((self.lbl_tcp, "TCP", "tcp"),
(self.lbl_udp, "UDP", "udp")):
             ok = self.etat[cle].startswith("écoute")
             lbl.configure(text=f"●  {nom}  {self.etat[cle]}",
                           fg=SURPLUS if ok else CONSO)
         self.lbl_dernier.configure(
             text=f"{self.nb_recus} messages reçus   dernier : "
                  f"{self.dernier}"
         )

     def _reset(self):
         self.vals = {c: "0" for c in CHAMPS}
         self.vals["NOM_NOEUD"] = "En attente d'un nœud"
         self.vals["SURFACE_HA"] = f"{SUPERFICIE_HA:.2f}"
         self.bilan.reset()
         self.bilan.calculer()
         self._maj_resultats_bilan()
         self._dessiner()

     @staticmethod
     def _nombre(valeur):
         try:
             n = float(str(valeur).replace(",", "."))
             return n if math.isfinite(n) else None
         except (ValueError, TypeError):
             return None

     def _poll(self):
         recu = recalcul = False
         try:
             while True:
                 champ, valeur = self.q.get_nowait()
                 recu = True

                 if champ == "__UDP__":
                     self.etat["udp"] = valeur
                     continue
                 if champ == "__TCP__":
                     self.etat["tcp"] = valeur
                     continue
                 if champ == "__ILLISIBLE__":
                     self.nb_recus += 1
                     self.dernier = f"message illisible {valeur}"
                     continue

                 self.nb_recus += 1
                 ok = self._appliquer(champ, valeur)
                 self.dernier = f"{champ}={valeur}" + (
                     "" if ok else " (champ inconnu)")
                 if ok and champ in CHAMPS_BILAN:
                     recalcul = True
         except queue.Empty:
             pass

         if recalcul:
             self._actualiser_bilan()
         if recu:
             self._dessiner()
             self._maj_statut()
         self.after(100, self._poll)

     def _appliquer(self, champ, valeur) -> bool:
         if champ not in CHAMPS:
             return False
         n = self._nombre(valeur)
         if n is None:
             self.vals[champ] = str(valeur)
         else:
             self.vals[champ] = f"{n:.0f}" if n == int(n) else f"{n:.2f}"
         return True

     def _actualiser_bilan(self):
         correspondances = {
             "nb_foyer": "NB_FOYER", "nb_magasin": "NB_COMMERCE",
             "nb_hopital": "NB_CLINIQUE", "nb_pv": "NB_UNITE_PV",
             "nb_eolien": "NB_UNITE_EOLIEN", "nb_pac": "NB_UNITE_PAC",
             "nb_centrale": "NB_UNITE_CENTRALE", "nb_batterie":
"NB_UNITE_BATTERIE",
         }
         for attribut, champ in correspondances.items():
             setattr(self.bilan, attribut, max(0, int(self._n(champ))))
         self.bilan.calculer()
         self._maj_resultats_bilan()

     def _maj_resultats_bilan(self):
         self.vals["SURCONSO_JOUR"] = f"{self.bilan.surconso_kwh:.2f}"
         self.vals["SURPROD_JOUR"] = f"{self.bilan.surprod_kwh:.2f}"

     def _fermer(self):
         self.destroy()


if __name__ == "__main__":
     Interface().mainloop()







