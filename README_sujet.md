# Bureau d'étude — Programmation orientée objet

## Dimensionnement d'un micro-réseau électrique

**UE N7EE01 — Architectures et développement de systèmes informatiques**  
**Travail en binôme — 4 séances de 3 h 30**


## 1. Objectifs et contexte

L'objectif est de développer une application C++ permettant de représenter les consommateurs et les producteurs d'un écoquartier, de les gérer au sein d'un nœud de réseau et d'estimer si la production annuelle couvre les besoins annuels. Le cas d'étude comprend 300 maisons individuelles (environ 1 000 habitants), des commerces et des cliniques.

![eco-quartier](fig/eco_quartier.svg)

Le travail met en pratique les classes, l'encapsulation, les constructeurs, la composition, l'héritage, le polymorphisme, les conteneurs de la bibliothèque standard, la gestion des ressources et les tests unitaires. La réalisation progresse par étapes : commencer par modéliser et tester les objets, puis construire le nœud, le compteur et la communication avec l'interface.

### Organisation et prérequis

- Travail en binôme, réparti sur quatre séances de 3 h 30.
- Les deux premières séances sont encadrées à temps complet ; les deux dernières, à temps partiel.
- Les notions fondamentales de C++ et de programmation orientée objet vues en cours sont considérées comme acquises.
- Dès qu'une instanciation ou une méthode est programmé, *testez-la* ! Il est *fortement déconseillé* d'écrire toutes les classes d'un seul coup et de tester ensuite !
- Le projet fourni utilise C++17 et CMake ou CodeBlock.
- Les consignes de compte-rendu publiées sur Moodle restent applicables.
- L'interface graphique fournie est écrite en Python. Sous Windows, `main.cpp` peut appeller `lancer_interface_graphique()` depuis `launch_gui.cpp`; le lancement utilise alors un environnement Conda qui doit être nommé `py-base`.

### Conventions d'écritures
L'idée est de suivre un maximum les conseils évoqués dans le [CppCoreGuidelines](https://github.com/isocpp/CppCoreGuidelines/tree/master).

#### Nommage
* noms des **fichiers** : lower_case ou lower-case, pas de caractères spéciaux (sauf '-' et '_'), d'accents, ni d'espaces
* nom des **classes** : PascalCase
* nom des **méthodes** : snake_case
* nom des **attributs** : snake_case
* *attributs privés* se terminent par le caractère '_'
* **constantes** : UPPER_CASE

#### Retours à la ligne
*Accolades égyptiennes* : accolade ouvrante en fin de ligne, accolade fermante seule sur une ligne

#### Indentation
* 4 espaces (ou une tabulation si éditeur configuré pour)
* après une accolade ouvrante '{' pour le corps d'une méthode, après les mots clés '*if*', '*for*', '*case*', ...
* après les mots clés '*public*', '*private*', '*protected*' pour les définir les attributs et les méthodes dans les fichiers .h


## 2. Description du système

L'écoquartier couvre 20 hectares. Un **nœud de réseau** rassemble les consommateurs et les producteurs. Un **compteur intelligent**, associé au nœud, maintient les consommations, les productions, les surfaces et le bilan énergétique. L'application C++ met également à jour un synoptique graphique grâce à des messages TCP.

### 2.1 Consommateurs

| Nom | Hypothèses par objet | Attribut spécifique (nom C++) |
|---|---|---|
| `Particulier` | Un groupe de 100 foyers ; 11 000 kWh/an et 400 m² par foyer, soit 1 100 000 kWh/an et 40 000 m² par groupe | `nombre_foyer_` (type : `int`): nombre de foyers |
| `Commerce` | 103 000 kWh/an ; 1 600 m² | `type_commerce_` (type: `std::string`) : type de commerce |
| `Clinique` | 750 000 kWh/an ; 3 500 m² | `nombre_etage_` (type : `int`) : nombre d'étages (4) |

Tous les consommateurs auront par ailleurs les attributs suivants :

| Attribut C++ | Type | Signification |
|---|---|---|
| `id_consommateur_` | `std::string` | Identifiant du type de consommateur, par exemple `PARTICULIER` |
| `nom_consommateur_` | `std::string` | Nom donné au consommateur |
| `surface_couverte_` | `float` | Surface occupée, en m² |
| `consommation_annuelle_` | `float` | Consommation d'énergie annuelle, en kWh/an |

### 2.2 Producteurs

Les valeurs ci-dessous sont harmonisées avec les données et le modèle employés dans le projet C++ fourni. La capacité nominale en kW et l'énergie annuelle en kWh/an sont des grandeurs différentes.

| Nom | Puissance ou capacité unitaire | Production annuelle modélisée | Surface | Attribut spécifique (nom C++) |
|---|---:|---:|---:|---|
| `PanneauPv` | 100 kW | 153 300 kWh/an | 800 m² | `puissance_m2_` (type : `float`): puissance surfacique, 187 W/m² |
| `Eolienne` | 150 kW | 182 500 kWh/an | 7 000 m² | `hauteur_mat_` (type : `float`) : hauteur du mât, 25 m |
| `Pac` | 100 kW | 525 600 kWh/an | 50 m² | `quantite_h2_annuelle_` (type : `float`) : quantité annuelle d'hydrogène, production / (16,5 kWh/kg) |
| `Centrale` | 50 kW | 438 000 kWh/an | 20 m² | `type_centrale_` (type: `std::string`): type de centrale, nucléaire |
| `Batterie` | 200 kWh de stockage (300 kW dans les données descriptives) | 73 000 kWh/an dans le modèle simplifié (200 × 365) | 100 m² | `capacite_stockage_unite_` (type : `float`) : capacité de stockage par unité |

Tous les producteurs auront aussi les attributs suivants :

| Attribut C++ | Type | Signification |
|---|---|---|
| `id_producteur_` | `std::string` | Identifiant de la filière, par exemple `PV` ou `EOLIEN` |
| `nom_producteur_` | `std::string` | Nom donné au producteur |
| `surface_couverte_` | `float` | Surface occupée, en m² |
| `production_annuelle_` | `float` | Production d'énergie annuelle modélisée, en kWh/an |
| `puissance_par_unite_` | `float` | Puissance nominale d'une unité, en kW |

> **Hypothèse à expliciter dans le compte-rendu :** une batterie stocke et restitue de l'énergie ; ce n'est pas une source primaire. Le modèle pédagogique fourni lui attribue une production annuelle simplifiée afin de pouvoir l'inclure dans le bilan. Discutez les limites de cette approximation. De même, le projet retient 100 kW pour le photovoltaïque et la PAC, 182 500 kWh/an pour l'éolienne et une surface de 20 m² pour la centrale ; ces valeurs prévalent sur les chiffres contradictoires figurant dans certaines versions du support.

## 3. Travail demandé

### 3.1 Côté consommateurs

Proposez un diagramme UML pour la classe mère `Consommateur` et ses classes dérivées. Identifiez les attributs à partir du § 2.1, les constructeurs et les méthodes. La classe mère doit afficher ses caractéristiques communes ; les classes dérivées doivent afficher à la fois les caractéristiques héritées et leurs attributs propres.

![Diagramme initial des classes consommateur](fig/diag_classe_consommateur_initial.svg)

### Implémentation

1. Téléchargez le projet initial de ce dépôt.
2. Déclarez les classes et méthodes en commençant par `Consommateur` et `Particulier`. Pour une classe mère, on crée un fichier .h dans lequel est décrite la structure de la classe, et un fichier .cpp dans lequel sont décrites les méthodes de la classe mère, toujours avec le constructeur (ici `consommateur.h` et `consommateur.cpp`). En C++, les descriptions et les méthodes des classes dérivées sont en général décrites dans ces mêmes fichiers que la classe mère. Ainsi :
    * la classe mère porte les attributs protégés communs et expose `affiche_caracteristique_consommateur()` et `affiche_caracteristique_consommateur_complete()`,
    * la classe dérivée, ici `Particulier`, redéfinit la méthode `affiche_caracteristique_consommateur_complete()` pour afficher ses propres attributs;
    * les accesseurs `get_consommation_annuelle()`, `get_surface_couverte()` et `get_id_consommateur()` doivent être utilisés lorsque ces valeurs doivent être consultées depuis une autre classe.
3. Implémentez le constructeur sans argument et le constructeur avec nom de `Particulier` d'après le template fourni dans le dépôt.

Un rappel de la structuration vous est proposé ci-dessous :

**Description de la classe mère**
```cpp
// fichier de description des classes : consommateur.h
class Consommateur {

protected :  // Attributs proteges
    //...

public  :  // Constructeurs et Methodes publiques
    //...

};
```

**Méthodes de la classe mère**
```cpp
// fichier de description des méthodes
Consommateur::Consommateur() {
}

Consommateur::Consommateur(std::string nom) {
}

void Consommateur::affiche_caracteristique_consommateur() {
}
```


**Description de la classe dérivée**
```cpp
// fichier de description des classes : consommateur.h
class Particulier:public Consommateur {

protected :  // Attributs proteges propres à la classe Particulier
    //...

public  :    // Constructeurs et Methodes publiques
    
};
```

**Méthodes de la classe dérivée**
```cpp
// fichier de description des méthodes
Particulier::Particulier() {
}

Particulier::Particulier(std::string nom):Consommateur(nom) {
}

void Particulier::affiche_caracteristique_consommateur_complete() {
}

```

Instanciez dans un fichier `main.cpp` deux objets, l'un avec le constructeur par défaut et l'autre avec un nom fourni. Appelez `affiche_caracteristique_consommateur_complete()` pour chacun et vérifiez leur construction et leur affichage.

**Programme principal main.cpp**
```cpp
#include <iostream>
#include "consommateur.h"

int main(){
    Particulier p1 ;
    Particulier p2("Groupe_Saint_Aubin_1") ;
    // Appel de la méthode d’affichage
    p1.affiche_caracteristique_consommateur_complete();
    p2.affiche_caracteristique_consommateur_complete();
}
```

### 3.2 Côté producteurs

Proposez le diagramme UML de la classe mère `Producteur` et de ses classes dérivées en vous reportant aux attributs du § 2.2.

![Diag classe producteur intial](fig/diag_classe_producteur_initial.svg)

### Implémentation

Déclarez `Producteur` et `Centrale` dans `producteur.h`, et leurs méthodes dans `producteur.cpp`.
Implémentez le constructeur constructeur avec paramètre (nom de `centrale`) d'après le template fourni dans le dépôt.

Créez dans `main.cpp` un objet `Centrale` nommé, puis vérifiez sa construction et l'affichage complet de ses caractéristiques avec `affiche_caracteristique_producteur_complete()`. La classe de base expose `affiche_caracteristique_producteur()` et les accesseurs `get_production_annuelle()`, `get_surface_couverte()` et `get_id()`.


### 3.3 Premier noeud élémentaire

Le noeud, dans une première version simplifiée, « connectera » ensemble un consommateur et un producteur. On choisit de réaliser un objet noeud par *composition* : un noeud est donc un nouvel objet composé d’autres objets. Dans notre cas, un objet noeud est composé d’un producteur pouvant être de n’importe quel type et d’un consommateur pouvant être de n’importe quel type.

![noeud elementaire](fig/noeud_elementaire.svg)

Faites évoluer le diagramme UML en y ajoutant `NoeudReseau` et les compositions avec un consommateur et un producteur. Dans cette première version, le nœud a, comme attributs, un nom et un pointeur vers chaque classe de base (`Consommateur` et `Producteur`) afin de pouvoir associer un objet de n'importe quelle classe dérivée.

Pour lier les cycles de vie d'un objet `NoeudReseau` et d'un `Consommateur` par exemple, il convient en C++ moderne d'utiliser un pointeur unique type `unique_ptr` qui évite d'utiliser les commandes `new` et `delete`. Ainsi, si l'objet de type `NoeudReseau` est détruit, l'objet de type `Consommateur` sera automatiquement détruit.

Dans le fichier `reseau.h` :
```cpp
std::unique_ptr<Consommateur> c1;
```

Dans le fichier `reseau.cpp` :
```cpp
c1 = std::make_unique<Particulier>();
```

Utilisez la déclaration du `NoeudReseau` dans le fichier `reseau.h` fourni ci-dessous et décrivez ses méthodes dans `reseau.cpp` (non fourni).

**fichier description reseau.h**
```cpp
class NoeudReseau {

protected :
    std::unique_ptr<Consommateur> c1;
    std::unique_ptr<Producteur> p1;
    std::string nom_noeud_ ;

public  :
    NoeudReseau(std::string);

    void gerer_consommateurs() ;
    void gerer_producteurs() ;
    void envoyer_messages_producteurs() ;
    void envoyer_messages_consommateurs() ;
}
```

Implémentez `gerer_consommateurs()` pour créer un `Particulier` dont le nom est demandé à l'utilisateur, puis afficher ses caractéristiques. Implémentez `gerer_producteurs()` de la même façon pour créer une `Centrale`. Accédez aux méthodes des objets pointés avec `->`.

Pour créer l’objet nœud, nous souhaitons avoir un menu interactif avec l’utilisateur pour choisir de gérer les consommateur ( en ajouter ou en retirer ) et de gérer les producteurs (en ajouter ou en retirer ), comme illustré ci-dessous :

![afichage menu principal](fig/affichage_menu_principal.svg)

Dans `main.cpp`, créez un `NoeudReseau` et un menu principal permettant de choisir la gestion des consommateurs, la gestion des producteurs ou la sortie, en utilisant le code ci-dessous :

```cpp

int main() {
    int choix = 0 ;
    NoeudReseau noeud_reseau("Saint Aubin") ;

    do {
        std::system("cls") ; // permet de re-initialiser affichage console
        std::cout << " =================================== " <<std::endl;
        std::cout << " ==          MENU PRINCIPAL       == " << std::endl;
        std::cout << " =================================== " <<std::endl <<std::endl;
        std::cout << " Que voulez-vous faire : " << std::endl << std::endl;
        std::cout << "1. Gérer les consommateurs " << std::endl;
        std::cout << "2. Gérer les producteurs " << std::endl;
        std::cout << "3. Quitter " << std::endl;
        std::cin >> choix;
        
        switch ( choix ) {
            case 1 : noeud_reseau.gerer_consommateurs() ; break ;
            case 2 : noeud_reseau.gerer_producteurs() ; break ;
            case 3 : break ;
        }
    }
    while ( choix !=3 ) ;
    return 0;
}
```


Testez le menu et vérifiez que les objets créés sont correctement initialisés.

### 3.4 Communication initiale avec l'interface

Pour communiquer avec l’interface afin de la mettre à jour en fonction des objets créés, on dispose d’un serveur qui permet de faire transiter des informations entre votre programme et l’interface.  

Ce serveur est déjà programmé et vous est fourni sous la forme d’une classe `ClientServeur`. Son utilisation est assez simple. Il suffit d’ajouter les fichiers `client_serveur.h` et `client_serveur.cpp` à votre projet. Vous pouvez ensuite instancier un objet type `ClientServeur` dans votre objet type `NoeudReseau`.

Ajoutez ainsi à `NoeudReseau` un attribut `serveur_` de type `ClientServeur` qui sera utilisé dans les méthodes que vous déclarerez `envoyer_messages_consommateurs()` et `envoyer_messages_producteurs()`.

Dans ces méthodes, pour utiliser l'objet `serveur_`, il suffit d'utiliser la méthode:

```cpp
serveur_.envoyer_message("127.0.0.1", "nom du champ à mettre à jour", valeur du champ);
```
où :
* "127.0.0.1" est l'adresse IP du client serveur *à ne pas modifier*,
* *"nom du champ à mettre à jour"* est un nom de champ de l'interface donné dans une table ci-après,
* *valeur du champ* est soit un `std::string` soit un `float`.

Commencez par compléter `envoyer_messages_consommateurs()` pour mettre à jour l'interface après la création du particulier. Envoyez `get_consommation_annuelle()` sous la clé `BESOIN_PARTICULIER_kWh`, puis `get_surface_couverte()` sous la clé `PARTICULIER_M2`. N'accédez pas directement aux attributs protégés de l'objet : si nécessaire, créez les accesseurs correspondants. Lancez l'interface fournie avec le projet et vérifiez les valeurs affichées.

### 3.5 Compléter les classes de consommateurs et de producteurs

Complétez le modèle après avoir vérifié `Particulier` et `Centrale` :

- côté consommateurs, ajoutez `Commerce` et `Clinique` ;
- côté producteurs, ajoutez `PanneauPv`, `Eolienne`, `Pac` et `Batterie`.

Pour chacune de ces classes, reprenez le diagramme UML, implémentez ses attributs, son constructeur et sa méthode d'affichage complète, puis instanciez un objet et vérifiez son affichage avant de passer à la classe suivante.

> Vous pouvez vous aider du diagramme UML et d’un LLM de votre choix (Claude Kaiku, GPT 4, Codestral…) afin de compléter chaque classe.


### 3.6 Remplacer les pointeurs unitaires par des listes

Faites évoluer `NoeudReseau` pour relier l'ensemble des consommateurs à l'ensemble des producteurs. Pour les listes, utilisez le type `std::vector`. Remplacez les pointeurs unitaires par deux collections de pointeurs polymorphes avec `std::vector<std::unique_ptr<Consommateur>> consommateurs_` et `std::vector<std::unique_ptr<Producteur>> producteurs_`.

Il sera possible d'utiliser les opérations usuelles du vecteur pour parcourir, ajouter, consulter, compter et retirer des éléments : `at()`, `push_back()`, `size()` et `erase()`.
Mettez en place les menus de gestion, en suivant l'ordre de travail du support suggéré ci-après.

> **Note** : le type `std::unique_ptr` (ou la commande `std::make_unique`) et le type `std::vector` nécessitent de rajouter respectivement les *include* suivants en entête du fichier '.h' :
> 
```cpp
#include <memory>
#include <vector>
```

#### Gestion des producteurs et consommateurs avec les listes

Pour utiliser les listes évoquées précédemment, nous proposons de mettre en place un menu interactif pour permettre à l’utilisateur d’ajouter (ou d’effacer) un producteur ou un consommateur des listes `producteurs_` et `consommateurs_`.

On ajoute ainsi deux méthodes à la classe `NoeudReseau` : `gerer_producteurs()` et `gerer_consommateurs`. Implémentez ces méthodes. Vous pourrez vous inspirer du code suivant :

```cpp
void NoeudReseau::gerer_producteurs() {
    int choix ;
    int quitter = 0 ;
    do {
        system("cls") ;
        std::cout << " == Menu des gestion des producteurs  ==" << endl ;
        std::cout << " Que voulez-vous faire : " << endl << endl ;
        std::cout << "1. Ajouter un producteur " << endl ;
        std::cout << "2. Retirer un producteur " << endl ;
        std::cin >> choix ;
        switch (choix) {
            case 1: Ajouter_Producteur() ; break ;
            case 2: Retirer_Producteur() ; break ;
        }
        std::cout << " Voulez vous quitter [0=NON / 1=[OUI] ? " << endl ;
        std::cin >> quitter ;
    }
    while(quitter==0) ;
}
```

On ajoutera à la classe `NoeudReseau` les attributs suivants pour comptabiliser les différentes types de producteurs et de consommateurs :

```cpp
int nombre_producteurs_ ;
int nombre_consommateurs_ ;

int nombre_producteurs_pv_ ;
int nombre_producteurs_eolien_ ;
int nombre_producteurs_centrale_ ;
int nombre_producteurs_batterie_ ;
int nombre_producteurs_pac_ ;

int nombre_consommateurs_particulier_ ;
int nombre_consommateurs_commerce_ ;
int nombre_consommateurs_clinique_ ;
```

#### Ajouter un producteur
`ajouter_producteur()` et `retirer_producteur()`.  

On proposera à l’utilisateur un autre menu interactif pour ajouter des éléments dans la liste des producteurs. Inspirer vous du code ci-dessous pour développer la méthode `ajouter_producteur()`  pour l’ensemble des producteurs, en développant notamment les méthodes pour ajouter un PV, un éolienne, … 


```cpp
void noeudReseau::ajouter_producteur() {
    int choix_producteur ;
    std::cout << " Voulez vous ajouter : "  << endl;
    std::cout << " 1. Panneau Photo  " << endl;
    std::cout << " 2. Eolienne " << endl;
    std::cout << " 3. Pile à Combustible " << endl;
    std::cout << " 4. Centrale " << endl;
    std::cout << " 5. Batterie " << endl;
    std::cin  >> choix_producteur ;
    switch ( choix_producteur ) {
        case 1 : ajouter_pv(); break;
        case 2 : ajouter_eolien();  break;
        case 3 : ajouter_pac();  break;
        case 4 : ajouter_centrale();  break;
        case 5 : ajouter_batterie();  break;
    }
}

void NoeudReseau::ajouter_pv() {
    std::cout << " Entrer le nom de votre PV [Unite de 150 kW] : ";
    cin >> nom;
    producteurs_.push_back(std::make_unique<PanneauPv>(nom));
    nombre_producteurs_ = static_cast<int>(producteurs_.size());
    ++nombre_producteurs_pv_;
}
```

Ajouter maintenant une méthode appelée `lister_producteurs()` permettant de lister l’ensemble des producteurs contenus dans la liste. On prendra soin dans l’affichage de cette liste de numéroter les éléments.


#### Retirer un producteur
On proposera également à l’utilisateur un menu interactif pour retirer des éléments de la liste des producteurs. Inspirer vous du code ci-dessous pour développer `retirer_producteur()` pour l’ensemble des producteurs. Le retrait identifie la filière à l'aide de `get_id()`.

```cpp
void NoeudReseau::retirer_producteur() {
    if (producteurs_.empty()) {
        std::cout << " Aucun Producteur a retirer." << std::endl;
        return;
    }
    cout << " Quel Producteur souhaitez vous retirer ? ";
    cin >> producteur_a_retirer;
    const std::size_t index = static_cast<std::size_t>(*producteur_a_retirer - 1);
    const std::string id = producteurs_.at(index)->get_id();
    if (id == "PV") {
        --nombre_producteurs_pv_;
    } else if (id == "EOLIEN") {
        ...
    }
    producteurs_.erase(producteurs_.begin() + index);
    nombre_producteurs_ = static_cast<int>(producteurs_.size());
}
```
   
#### Ajouter et retirer un consommateur
On proposera également à l’utilisateur un menu interactif pour ajouter des éléments dans la liste des consommateurs. Inspirer vous du code ci-dessous pour développer la méthode `ajouter_consommateur()` pour l’ensemble des consommateurs.

```cpp
void NoeudReseau::ajouter_consommateur() {
    std::cout << " Voulez vous ajouter : "  << std::endl ;
    std::cout << " 1. Particulier [Groupe de 100 Foyers] " << std::endl ;
    std::cout << " 2. Commerce [Unitaire]" << std::endl ;
    std::cout << " 3. Clinique [Unitaire]" << std::endl ;
    cin >> choix_consommateur
    switch ( choix_consommateur ) {
        case 1 : ajouter_particulier() ; break;
        case 2 : ajouter_commerce() ; break;
        case 3 : ajouter_clinique() ; break;
    }
}

void NoeudReseau::ajouter_particulier() {    
}
```

Réaliser la programmation de la méthode `lister_consommateurs()` permettant de lister l’ensemble des consommateurs
Réaliser la programmation de la méthode `retirer_consommateur()` permettant de retirer un consommateur de la liste


### 3.7 Ajouter le compteur intelligent

Pour finaliser l’application, nous allons maintenant rajouter un compteur intelligent sur ce noeud réseau. Son rôle sera de répertorier diverses informations sur les éléments et les énergies associées à ce réseau. Ce compteur sera lui-même un objet qui sera rajouté par composition à l’objet de type `NoeudReseau`. 

Pour vous aider à identifier les attributs et les méthodes de cette classe compteur, vous trouverez ci-dessous l’ensemble des grandeurs que l’on souhaite que ce compteur calcule.

```cpp
// consommations par consommateurs 
float consommation_energetique_particulier_ = 0.0F ;
float consommation_energetique_commerce_ = 0.0F ;
float consommation_energetique_clinique_ = 0.0F ;
// production par producteur
float production_energetique_pv_ = 0.0F ;
float production_energetique_eolien_ = 0.0F ;
float production_energetique_centrale_ = 0.0F ;
float production_energetique_pac_ = 0.0F ;
float production_energetique_batterie_ = 0.0F ;
float production_energetique_pv_percent_ = 0.0F ;
float production_energetique_eolien_percent_ = 0.0F ;
float production_energetique_centrale_percent_ = 0.0F ;
float production_energetique_pac_percent_ = 0.0F ;
float production_energetique_batterie_percent_ = 0.0F ;
// Surfaces par consommateur ou producteur
float surface_totale_pv_ = 0.0F ;
float surface_totale_eolien_ = 0.0F ;
float surface_totale_pac_ = 0.0F ;
float surface_totale_batterie_ = 0.0F ;
float surface_totale_centrale_ = 0.0F ;
float surface_totale_commerce_ = 0.0F ;
float surface_totale_particulier_ = 0.0F ;
float surface_totale_clinique_ = 0.0F ;
// Surface totale
float surface_totale_couverte_ = 0.0F ;
// Bilan énergétique
float energie_consommateur_total_ = 0.0F ;
float energie_producteur_totale_ = 0.0F ;
float besoin_energetique_couvert_percent_ = 0.0F ;
```

Il faudra donc des méthodes capables :

**en cas d’ajout ou de retrait d’un consommateur**, et selon son type ( particulier, commerce ou clinique), de mettre à jour la consommation annuelle énergétique totale et la surface totale couverte par tous les consommateurs du même type.

```cpp
void ajouter_consommation_surface_particulier(float,float) ;
void ajouter_consommation_surface_commerce(float,float) ;
void ajouter_consommation_surface_clinique(float,float) ;
void retirer_consommation_surface_particulier(float,float) ;
void retirer_consommation_surface_commerce(float,float) ;
void retirer_consommation_surface_clinique(float,float) ;
```

**en cas d’ajout ou de retrait d’un producteur**, et selon son type, de mettre à jour la production annuelle énergétique totale et la surface totale couverte par tous les producteurs du même type.

```cpp
void ajouter_production_surface_pv(float,float) ;
void ajouter_production_surface_eolien(float,float) ;
void ajouter_production_surface_pac(float,float) ;
void ajouter_production_surface_batterie(float,float) ;
void ajouter_production_surface_centrale(float,float) ;
void retirer_production_surface_pv(float,float) ;
void retirer_production_surface_eolien(float,float) ;
void retirer_production_surface_pac(float,float) ;
void retirer_production_surface_batterie(float,float) ;
void retirer_production_surface_centrale(float,float) ;
```

**de réaliser un bilan énergétique complet** du noeud en utilisant les attributs des consommateurs et des producteurs :

```cpp
void bilan_energetique_producteur();
void bilan_energetique_consommateur();
void bilan_energetique();
```


### 3.8 Compléter les messages vers l'interface

Complétez `envoyer_messages_consommateurs()` et `envoyer_messages_producteurs()` pour transmettre les valeurs du compteur et les effectifs du nœud. Utilisez les noms de champs de l'interface :

| Groupe | Champs |
|---|---|
| Consommateurs | `NB_FOYER`, `PARTICULIER_M2`, `BESOIN_PARTICULIER_kWh`, `NB_COMMERCE`, `COMMERCE_M2`, `BESOIN_COMMERCE_kWh`, `NB_CLINIQUE`, `CLINIQUE_M2`, `BESOIN_CLINIQUE_kWh` |
| Bilan et nœud | `NOM_NOEUD`, `BESOIN_CONSOMMATEUR_kWh`, `BAR_CONSOMMATEUR_COUVERTURE` |
| Producteurs | Pour chaque type `PV`, `EOLIEN`, `BATTERIE`, `CENTRALE` et `PAC` : `PRODUCTION_<TYPE>_kWh`, `NB_UNITE_<TYPE>`, `<TYPE>_M2` et `BAR_<TYPE>_PERCENT` |

Testez la mise à jour de l'interface pour les consommateurs, les producteurs et le bilan énergétique du nœud.

### 3.9 Exploitation de l'application

À l'aide de l'application et des informations fournies par l'interface, proposez un dimensionnement du réseau électrique de l'écoquartier. Il n'existe pas de solution unique : analysez et commentez la configuration choisie, puis justifiez les proportions retenues pour les différents producteurs.

## 4. Livrables et vérifications

Un compte-rendu par groupe est à remettre sur le travail effectué. Respectez les consignes de rédaction publiées sur Moodle.
