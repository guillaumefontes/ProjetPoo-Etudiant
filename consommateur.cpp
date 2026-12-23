#include "consommateur.h"

// Méthodes de la classe Consommateur
Consommateur::Consommateur() {
}

Consommateur::Consommateur(std::string nom) {
}

void Consommateur::affiche_caracteristique_consommateur() {
}

// Méthodes de la classe Particulier
Particulier::Particulier() {
}

Particulier::Particulier(std::string nom) : Consommateur(nom) {
}

void Particulier::affiche_caracteristique_consommateur_complete() {
}
