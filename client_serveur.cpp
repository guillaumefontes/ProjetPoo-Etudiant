#include <winsock2.h>
#include <ws2tcpip.h>

#include <algorithm>
#include <iostream>
#include <limits>
#include <string>

#include "client_serveur.h"

namespace {

class WinsockSession {
public:
    WinsockSession()
    {
        initialized_ = WSAStartup(MAKEWORD(2, 2), &data_) == 0;
        if (!initialized_) {
            std::cerr << "Erreur de l'initialisation de Winsock : "
                      << WSAGetLastError() << '\n';
        }
    }

    ~WinsockSession()
    {
        if (initialized_) {
            WSACleanup();
        }
    }

    WinsockSession(const WinsockSession&) = delete;
    WinsockSession& operator=(const WinsockSession&) = delete;

    bool initialized() const
    {
        return initialized_;
    }

private:
    WSADATA data_{};
    bool initialized_ = false;
};

class SocketHandle {
public:
    explicit SocketHandle(SOCKET socket = INVALID_SOCKET) : socket_(socket) {}

    ~SocketHandle()
    {
        reset();
    }

    SocketHandle(const SocketHandle&) = delete;
    SocketHandle& operator=(const SocketHandle&) = delete;

    SOCKET get() const
    {
        return socket_;
    }

    bool valid() const
    {
        return socket_ != INVALID_SOCKET;
    }

    void reset(SOCKET socket = INVALID_SOCKET)
    {
        if (valid()) {
            closesocket(socket_);
        }
        socket_ = socket;
    }

private:
    SOCKET socket_ = INVALID_SOCKET;
};

} // namespace

bool ClientServeur::envoyer_message_brut(
    const char* host,
    const std::string& message)
{
    if (host == nullptr || message.empty()) {
        std::cerr << "Erreur d'envoi : hote ou message invalide.\n";
        return false;
    }

    WinsockSession winsock;
    if (!winsock.initialized()) {
        return false;
    }

    addrinfo hints{};
    hints.ai_family = AF_INET;
    hints.ai_socktype = SOCK_STREAM;
    hints.ai_protocol = IPPROTO_TCP;

    addrinfo* addresses = nullptr;
    const std::string port_string = std::to_string(port_);
    const int address_result =
        getaddrinfo(host, port_string.c_str(), &hints, &addresses);
    if (address_result != 0) {
        std::cerr << "Erreur de resolution de l'hote : "
                  << gai_strerrorA(address_result) << '\n';
        return false;
    }

    SocketHandle socket;
    int last_error = 0;
    for (addrinfo* address = addresses; address != nullptr;
         address = address->ai_next) {
        socket.reset(::socket(
            address->ai_family,
            address->ai_socktype,
            address->ai_protocol));

        if (!socket.valid()) {
            last_error = WSAGetLastError();
            continue;
        }

        if (::connect(socket.get(), address->ai_addr,
                      static_cast<int>(address->ai_addrlen)) == 0) {
            break;
        }

        last_error = WSAGetLastError();
        socket.reset();
    }

    freeaddrinfo(addresses);

    if (!socket.valid()) {
        std::cerr << "Erreur de connexion au serveur : "
                  << last_error << '\n';
        return false;
    }

    std::size_t sent_total = 0;
    while (sent_total < message.size()) {
        const std::size_t remaining = message.size() - sent_total;
        const int chunk_size = static_cast<int>(
            std::min(remaining,
                     static_cast<std::size_t>(
                         std::numeric_limits<int>::max())));
        const int sent = ::send(
            socket.get(),
            message.data() + sent_total,
            chunk_size,
            0);

        if (sent == SOCKET_ERROR) {
            std::cerr << "Erreur d'envoi : "
                      << WSAGetLastError() << '\n';
            return false;
        }
        if (sent == 0) {
            std::cerr << "Erreur d'envoi : connexion fermee.\n";
            return false;
        }

        sent_total += static_cast<std::size_t>(sent);
    }

    return true;
}

bool ClientServeur::envoyer_message(
    const char* host,
    const std::string& cle,
    const std::string& valeur)
{
    return envoyer_message_brut(host, cle + "|" + valeur);
}

bool ClientServeur::envoyer_message(
    const char* host,
    const std::string& cle,
    float valeur)
{
    return envoyer_message_brut(host, cle + "|" + std::to_string(valeur));
}
