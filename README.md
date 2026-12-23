# Dimensionnement d'un micro-réseau

Application C++ de gestion des producteurs et consommateurs d'un micro-réseau, accompagnée d'une interface graphique Python.
Le sujet associé au développement de cette application est disponible via ce fichier [README_sujet](./README_sujet.md).

## Prérequis

Sous Windows, installer :

- un compilateur C++17, CMake 3.16 ou plus récent et Ninja, par exemple avec MSYS2 ;
- une distribution python pour lancer l'interface graphique.

Python n'est **pas nécessaire pour compiler** le programme C++. Il est nécessaire pour l'interface `gui.py`, qui utilise :

- `tkinter` et `tkinter.font`, fournis avec Python lorsqu'il est installé avec Tk ;
- **Pillow** (`PIL`), le seul paquet Python externe requis.

Le programme C++ peut lancer l'interface grâce au fichier `launch_gui.cpp` qui peut être appelée depuis `main.cpp`.
Il le fait par défaut avec la commande `conda run -n py-base python`. L'environnement Conda doit donc s'appeler `py-base` et `conda` doit être accessible dans le terminal.
Sinon, cette commande doit être modifiée dans le fichier `launch_gui.cpp`.

L'interface peut aussi être lancée manuellement via la commande python `python gui.py` dans uen console où le chemin vers l'executable `python` doit être connu.

L'interface écoute sur `127.0.0.1:12345`. Sans elle, l'application console peut démarrer, mais le synoptique ne sera pas disponible.

## Configurer, compiler et lancer

Deux possibilités :
* utiliser le projet *CodeBlock* en ouvrant sous CodeBlock le fichier `projet_poo_eco_quartier.cbp`,
* utiliser une console comme *PowerShell* avec des commandes utilisant CMake.

Pour PowerShell, à la racine du projet, les commandes suivantes utilisent CMake supposé être installé dans `C:\msys64\mingw64\bin` :

```powershell
C:\msys64\mingw64\bin\cmake.exe -S . -B build
C:\msys64\mingw64\bin\cmake.exe --build build
.\build\projet_etudiant.exe
```

La première commande configure le projet, la deuxième le compile et la troisième lance l'application. Ajouter `C:\msys64\mingw64\bin` au `PATH` du terminal si CMake ne trouve pas Ninja ou le compilateur :

```powershell
$env:Path = "C:\msys64\mingw64\bin;$env:Path"
```

Si un dossier `build` existant provient d'un autre emplacement ou d'une autre configuration, choisir un nouveau dossier et remplacer `build` dans les trois commandes ou encore supprimer ce dossier.

Pour exécuter les tests après compilation :

```powershell
C:\msys64\mingw64\bin\ctest.exe --test-dir build --output-on-failure
```
