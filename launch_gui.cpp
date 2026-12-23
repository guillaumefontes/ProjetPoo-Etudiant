#include "launch_gui.h"

#ifdef _WIN32

#include <chrono>
#include <filesystem>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>

bool lancer_interface_graphique()
{
    wchar_t executable_path[MAX_PATH];
    const DWORD longueur = GetModuleFileNameW(
        nullptr, executable_path, MAX_PATH);
    if (longueur == 0 || longueur == MAX_PATH) {
        std::cerr << "Impossible de trouver le chemin de l'executable.\n";
        return false;
    }

    const std::filesystem::path executable_dir =
        std::filesystem::path(executable_path).parent_path();
    const std::filesystem::path script_dans_build = executable_dir / "gui.py";
    const std::filesystem::path script_dans_projet =
        std::filesystem::current_path() / "gui.py";
    const std::filesystem::path script =
        std::filesystem::exists(script_dans_build)
            ? script_dans_build
            : script_dans_projet;

    if (!std::filesystem::exists(script)) {
        std::cerr << "Interface graphique introuvable : "
             << script.string() << '\n';
        return false;
    }

    std::wstring commande =
        L"cmd.exe /d /c conda run -n py-base python \"" +
        script.wstring() + L"\"";
    std::vector<wchar_t> ligne_commande(commande.begin(), commande.end());
    ligne_commande.push_back(L'\0');

    STARTUPINFOW demarrage{};
    demarrage.cb = sizeof(demarrage);
    PROCESS_INFORMATION processus{};

    if (!CreateProcessW(
            nullptr,
            ligne_commande.data(),
            nullptr,
            nullptr,
            FALSE,
            0,
            nullptr,
            script.parent_path().wstring().c_str(),
            &demarrage,
            &processus)) {
        std::cerr << "Impossible de lancer gui.py. Code erreur : "
             << GetLastError() << '\n';
        return false;
    }

    CloseHandle(processus.hThread);
    CloseHandle(processus.hProcess);

    WSADATA donnees_winsock{};
    if (WSAStartup(MAKEWORD(2, 2), &donnees_winsock) != 0) {
        std::cerr << "Impossible d'initialiser Winsock pour attendre gui.py.\n";
        return false;
    }

    sockaddr_in adresse{};
    adresse.sin_family = AF_INET;
    adresse.sin_port = htons(12345);
    inet_pton(AF_INET, "127.0.0.1", &adresse.sin_addr);

    bool serveur_pret = false;
    for (int tentative = 0; tentative < 100 && !serveur_pret; ++tentative) {
        SOCKET socket = ::socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
        if (socket != INVALID_SOCKET) {
            serveur_pret = ::connect(
                socket,
                reinterpret_cast<const sockaddr*>(&adresse),
                sizeof(adresse)) == 0;
            closesocket(socket);
        }

        if (!serveur_pret) {
            std::this_thread::sleep_for(std::chrono::milliseconds(100));
        }
    }

    WSACleanup();
    if (!serveur_pret) {
        std::cerr << "Le serveur TCP de gui.py n'est pas disponible.\n";
    }
    return serveur_pret;
}

#endif
