### How to work debug session with docker ###

* add the submodule from bitbucket
  *  git submodule add https://bitbucket.org/wemblee/shared-lambda shared
  *  git submodule init
  *  git submodule update --remote
  *  git add .\.gitmodules shared
  *  git commit -am "ajout du code partagé"
  *  git push
  
* made a copy of the ".env.example" and rename it ".env"
  * pass the "DEBUG" variable at "True" 
  
* in the IDE edit a new configuration "Python server debug" and edit it
    * in the "IDE host name" write "host.docker.internal"
    * in the "Port" write "5678"
    * in the "Path mappings" clic on the folder
    * write in the "local path" the origin of the local folder in my case "G:/Wemblee/projet"
    * in "Remote path" write "/"
  
* run the debug server
* run docker with "docker-compose up --build"
* when the docker is started you will be redirect on the app press F9 to start the debug
* put an endpoint in the code
* run a test in postman with the classic port in the app.py at app.listen in this case "6586"

### How to connect this docker container with another ###
* if not docker network exists yet on your environment, run "docker network create connectors_network"
* if other services from other projects are not connected to this network while being required to, add it in their docker-compose file too