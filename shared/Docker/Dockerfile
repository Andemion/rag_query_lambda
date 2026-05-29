FROM public.ecr.aws/lambda/python:3.11

WORKDIR ${APP_DIR}

SHELL ["/bin/bash", "--login", "-c"]

COPY dockers/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

SHELL ["conda", "run", "-n", "base", "/bin/bash", "-c"]
COPY .. .

ENTRYPOINT [ "/bin/bash", "-c", "echo DEPLOY_TARGET=\"$DEPLOY_TARGET\"; if [ \"$DEPLOY_TARGET\" = \"ecs\" ]; then echo \"DEPLOY_TARGET est ECS, lancement de l'application pour ECS.\"; python entrypoint.py; else echo \"DEPLOY_TARGET n'est pas ECS, lancement en mode Lambda.\"; python -m awslambdaric entrypoint.lambda_handler; fi" ]