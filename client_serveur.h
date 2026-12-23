#ifndef CLIENT_SERVEUR_H_INCLUDED
#define CLIENT_SERVEUR_H_INCLUDED

#include <string>
#include <winsock2.h>

class ClientServeur {

private :

    int port_ = 12345 ;

    bool envoyer_message_brut(const char*, const std::string&);

public  :
    ClientServeur() = default;
    bool envoyer_message(const char*, const std::string&, float);
    bool envoyer_message(const char*, const std::string&, const std::string&);


};


#endif // CLIENT_SERVEUR_H_INCLUDED
