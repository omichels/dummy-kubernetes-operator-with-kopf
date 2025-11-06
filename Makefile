all: build

build:
	docker build . -t registry.docker.com/olivermichelsbechtle/appian-dummy-opeator:latest

push:
	docker push registry.docker.com/olivermichelsbechtle/appian-dummy-opeator:latest
