import json
import logging
import time
import traceback

import Levenshtein
import openai
import tiktoken
import os


def generate_nature_filter(clause_elements: list[str]) -> list[dict]:
    # Génère un filtre de nature
    # Ignore les mots qui peuvent matcher différente nature en même temps
    # Ajoute le vocabulaire nécessaire qui peut être implicite pour le notaire
    # Par exemple, transforme "contrat de séparation" en "mariage séparation"
    # Méthode destinée à l'amélioration continue
    checked_clauses = []

    for clause_elem in clause_elements:
        clause_elem = clause_elem.lower()
        if len(clause_elem) > 2:
            distances = [Levenshtein.distance(clause_elem, ignored_token) for
                         ignored_token in {"contrat", "déclaration"}]
            # dist_Levenshtein(mot1, mot2) = 2 <=> il faut faire 2 transformation pour passer de mot1 à mot2
            if all(distance > 2 for distance in distances):
                if "copro" in clause_elem or "co-pro" in clause_elem:
                    checked_clauses.append("copro")

                elif Levenshtein.distance(clause_elem, "meubles") <= 2:
                    checked_clauses.append("meubles")

                elif Levenshtein.distance(clause_elem, "acquets") <= 2:
                    checked_clauses.append("acquets")

                elif Levenshtein.distance(clause_elem, "reduite") <= 2:
                    checked_clauses.append("reduite")

                elif Levenshtein.distance(clause_elem, "biens") <= 1:
                    checked_clauses.append("biens")

                elif Levenshtein.distance(clause_elem, "communaute") <= 3:
                    checked_clauses.append("communaute")

                elif Levenshtein.distance(clause_elem, "universelle") <= 3:
                    checked_clauses.append("universelle")

                elif Levenshtein.distance(clause_elem, "separation") <= 3:
                    checked_clauses.append("separation")

                else:
                    checked_clauses.append(clause_elem)

    checked_clauses = set(checked_clauses)
    filters = []
    pop_list = []
    if {'meubles', 'acquets'} & checked_clauses:
        filters.append({
            "match": {
                "metadata.nature": {
                    "query": "mariage communaute meubles acquets",
                    "operator": "and",
                    "fuzziness": "auto"
                }
            }
        })
        pop_list += ['meubles', 'acquets']

    if {'biens', 'acquets'} & checked_clauses:
        filters.append({
            "match": {
                "metadata.nature": {
                    "query": "mariage communaute biens reduite acquets",
                    "operator": "and",
                    "fuzziness": "auto"
                }
            }
        })
        pop_list += ['biens', 'acquets']

    if {'participation', 'acquets'} & checked_clauses:
        filters.append({
            "match": {
                "metadata.nature": {
                    "query": "mariage participation acquets",
                    "operator": "and",
                    "fuzziness": "auto"
                }
            }
        })
        pop_list += ['participation', 'acquets']

    if 'separation' in checked_clauses:
        filters.append({
            "match": {
                "metadata.nature": {
                    "query": "mariage separation biens",
                    "operator": "and",
                    "fuzziness": "auto"
                }
            }
        })
        pop_list.append("separation")

    if {'communaute', 'universelle'} & checked_clauses:
        filters.append({
            "match": {
                "metadata.nature": {
                    "query": "mariage communaute universelle",
                    "operator": "and",
                    "fuzziness": "auto"
                }
            }
        })

    checked_clauses -= set(pop_list)

    for clause in checked_clauses:
        filters.append({
            "match": {
                "metadata.nature": {
                    "query": clause,
                    "fuzziness": "auto"
                }
            }
        })
    return filters


def gpt_analyse_question(logger: logging.Logger, current_question: dict, current_filters: list):
    #######
    # Analyser la question pour identifier les filtres et le coeur de la question
    openai.organization = os.getenv('OPENAI_ORGANIZATION')
    openai.api_key = os.getenv('OPENAI_API_KEY')

    closed_filter_types = ["date"]
    open_filter_types = ["parties", "notaires", "adresse", "nature"]
    response_schema = {
        "type": "object",
        "properties": {
            "question_core": {
                "type": "string",
                "description": "La partie de la question destinée à être représentée par un vecteur pour rechercher "
                               "le contenu permettant de répondre à la question."
            },
            "filters": {
                "type": "array",
                "items": {
                    "type": "object",
                    "description": "La liste des filtres à valeur fermée identifiés dans la question pour restreindre "
                                   "l'ensemble de vecteur dans lequel faire la recherche.",
                    "properties": {
                        "filter_type": {
                            "type": "string",
                            "description": "Le type du filtre identifié.",
                            "enum": closed_filter_types + open_filter_types
                        },
                        "filter_value": {
                            "type": "string",
                            "description": "La valeur de ce filtre extraite ou déduite depuis le texte de la question."
                        }
                    }
                }
            }
        }
    }
    if current_filters:
        response_schema["properties"]["keep_current_filters"] = {
            "type": "boolean",
            "description": "Un booléen indiquant s'il faut maintenir les filtres de recherches actifs lors de la "
                           "question précédente."
        }
    functions = [{"name": "analyze_user_question", "parameters": response_schema}]

    messages = [
        {"role": "system",
         "content": "Votre tâche est d'analyser une question destinée à être posée à un référentiel vectoriel de RAG. "
                    "Ces questions seront posées par un collaborateur d'une étude notariale pour faciliter son "
                    "travail. Votre objectif est d'une part d'identifier la ou les parties de la question qui "
                    "permettront de faire la recherche vectorielle par similarité de contenu. D'autre part, "
                    "vous devez identifier les filtres qui peuvent être formulés dans la question. Différents types "
                    "de filtres peuvent être identifiés et sont énumérés dans le JSON fourni en paramètre. N'inventez "
                    "jamais de type de filtre. La valeur d'un filtre doit être extraite depuis le contenu de la "
                    "question. Cette valeur doit être la plus concise possible. Ainsi, si 'Mr BRUN' apparaît dans la "
                    "question, vous devez extraire comme valeur de filtre 'BRUN'. Les libellés d'adresse doivent par "
                    "contre être complets pour éviter les ambiguïtés entre nom de rue et de ville. Par exemple, si 'rue"
                    " de Bercy' apparaît dans la question, le filtre d'adresse identifié devrait être 'rue de Bercy'."
                    " Cette extraction est une tâche "
                    "complexe, prenez le temps nécessaire pour y répondre correctement. Si l'utilisateur demande de "
                    "filtrer par rapport à une date, il faut faudra construire le filtre OpenSearch correspondant. Pour"
                    " cela vous devrez identifier les bornes temporelles et les opérateurs néceessaires. Ainsi, si "
                    "'rédigée après 2018' apparaît dans la question alors le filtre de date que vous devrez extraire"
                    " est {\"gte\": \"01/01/2018\"}'. Si la question porte sur 'une clause d'un acte de 2023',"
                    " alors le filtre que vous devrez extraire est : '\"date\": {\"gte\": \"01/01/2023\", "
                    "\"lt\": \"01/01/2024\"}'. Si l'utilisateur recherche 'une clause de mars 2022', alors le filtre"
                    " que vous devrez extraire est '\"date\": {\"gte\": \"01/03/2022\", \"lt\": \"01/04/2022\"}'. Dans "
                    "nos cas d'usage, un filtre de 'nature' pourrait avoir comme valeur 'VENTE', 'MAINLEVEE', 'DONATION"
                    " ou encore d'autres natures de documents qu'un notaire peut être amené à traiter. Un filtre de "
                    "'nature' sera souvent indiquer comme un qualificatif de dossier. Par exemple si la question "
                    "'dans le dossier de d'apport de...', le filtre de 'nature' aura 'APPORT' comme valeur. La nature "
                    "peut aussi directement être donnée. Par exemple, si la question contient 'trouve moi une clause "
                    "dans la reconnaissance de dette de Mme ...', le filtre de 'nature' aura 'RECONNAISSANCE DE DETTE' "
                    "comme valeur. Si l'utilisateur demande des renseignements sur le 'modele 1', le filtre de nature"
                    " aura pour valeur 'MODELE_1'."}]

    if current_filters:
        messages.append(
            {"role": "system",
             "content": "Vous devrez déterminer si la question de l'utilisateur doit utiliser les mêmes filtres que "
                        "sa question précédente. Ces filtres permettent de réduire les recherches vectorielles "
                        "seulement aux portions de documents concernées par la question. Il vous faut donc identifier "
                        "si la question porte toujours sur le même document ou si l'utilisateur a souhaité changé de "
                        "cible. Vous l'indiquerez dans le champ 'keep_current_filters' du JSON de votre réponse. Si un "
                        "est déjà actif et que l'utilisateur pose une question qui semble générique, maintenez le "
                        "filtre existant. Point d'attention: si l'utilisateur fait une demande par rapport à une zone "
                        "ou un type de zone, n'établissez pas de filtre sur celle-ci et laissez cela à la recherche"
                        "vectorielle."}
        )

        messages.append({"role": "user",
                         "content": f"La question de l'utilisateur est : <<<{current_question['content']}>>>. Les "
                                    f"filtres courants sont : ###" + json.dumps(current_filters) +
                                    f"###. Répondez en suivant le schéma JSON fournit dans les paramètres de l'appel."})
    else:
        messages.append({"role": "user",
                         "content": f"La question de l'utilisateur est : <<<{current_question['content']}>>>. "
                                    f"Répondez en suivant le schéma JSON fournit dans les paramètres de l'appel."})

    try:
        response_content, retry_count = None, 0
        while (not response_content) and (retry_count < 10):
            logger.info(f"Analyze question, call attempt {retry_count}")
            response = openai.chat.completions.create(
                model="gpt-4o-2024-08-06",
                response_format={"type": "json_object"},
                messages=messages,
                functions=functions
            )
            response_content = response.choices[0].message.content
            if response_content is None:
                response_content = response.choices[0].message.function_call.arguments
            retry_count += 1
            time.sleep(1)

        model_response = json.loads(response_content)

        logger.info(f"Analyze question, model_response : {response_content}")

        ### Gestion des questions sans cible (juste avec des filtres)
        question_core = "clause"
        if "question_core" in model_response:
            question_core = model_response["question_core"]

        response = openai.embeddings.create(input=question_core, model="text-embedding-3-small")
        question_vector = response.data[0].embedding

        #######
        # Traitement des filtres identifiés par le modèle
        search_filters, show_filters = [], []
        if "keep_current_filters" in model_response and model_response["keep_current_filters"]:
            search_filters = current_filters

        if "filters" in model_response:
            filters = model_response["filters"]
            for extracted_filter in filters:
                filter_type = extracted_filter["filter_type"]
                if filter_type == "date":
                    date_filter = {
                        "range": {
                            "metadata.dateSignature": json.loads(extracted_filter["filter_value"])
                        }
                    }
                    search_filters.append(date_filter)

                else:
                    clause_elems = extracted_filter["filter_value"].split(' ')
                    if filter_type == "adresse":
                        if len(clause_elems) > 2:
                            new_filter = {
                                "span_near": {
                                    "slop": 0,
                                    "in_order": True,
                                    "clauses": []
                                }
                            }

                            for clause_elem in clause_elems:
                                new_filter["span_near"]["clauses"].append({
                                    "span_multi": {
                                        "match": {
                                            "fuzzy": {
                                                "metadata.adresse": {
                                                    "value": clause_elem,
                                                    "fuzziness": "auto"
                                                }
                                            }
                                        }
                                    }
                                })

                        else:
                            new_filter = {
                                "match": {
                                    "metadata.adresse": {
                                        "query": clause_elems[0],
                                        "fuzziness": "auto"
                                    }
                                }
                            }

                        search_filters.append(new_filter)

                    else:
                        if filter_type == "nature":
                            nature_filters = generate_nature_filter(clause_elems)
                            if nature_filters:
                                search_filters += nature_filters
                        else:
                            for clause_elem in clause_elems:
                                if filter_type in closed_filter_types:
                                    new_filter = {
                                        "term": {
                                            f"metadata.{filter_type}.keyword": clause_elem
                                        }
                                    }

                                else:
                                    new_filter = {
                                        "match": {
                                            f"metadata.{filter_type}": {
                                                "query": clause_elem,
                                                "fuzziness": "auto"
                                            }
                                        }
                                    }

                                if new_filter and new_filter not in search_filters:
                                    search_filters.append(new_filter)

                show_filters.append(extracted_filter["filter_value"])

        return question_vector, search_filters, show_filters

    except Exception as e:
        logger.error(f"Il y eu une erreur lors de l'analyse de la question de l'uilisateur avec OpenAI : " + str(e))
        logger.error(str(e.args))
        error_message = traceback.format_exc()
        logger.error(error_message)
        return None, None, None


def gpt_generate_answer(logger: logging.Logger, context: list, chat_history: list):
    openai.organization = os.getenv('OPENAI_ORGANIZATION')
    openai.api_key = os.getenv('OPENAI_API_KEY')

    try:
        response_schema = {
            "type": "object",
            "properties": {
                "response": {
                    "type": "string",
                    "description": "La réponse à la question formulée par l'utilisateur. Cette réponse doit être "
                                   "formulée en langue naturelle."
                },
                "bloc_ids": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "description": "Un identifiant associé à un bloc de contexte duquel vous avez extrait des "
                                       "informations pour formuler la réponse."
                    }
                }
            }
        }

        functions = [{"name": "answer_to_user_from_context", "parameters": response_schema}]

        current_question = chat_history.pop(-1)
        chat_history.extend([
            {"role": "system",
             "content": "Votre tâche est de fonctionner comme un clausier en extrayant des informations d'actes "
                        "notariés passés. Votre rôle est d'extraire les clauses demandées par l'utilisateur."
                        "Ne formulez pas de réponse uniquement basée sur vos connaissances externes."},


            {"role": "system",
             "content": "Les blocs de texte issus d'actes dans lesquels vous devez chercher des informations peuvent "
                        "être issus de fichiers différents, et ainsi concerner des personnes et des transactions "
                        "différentes. Vous pourrez le constater dans les metadata de chaque bloc. Les blocs sont dans "
                        "le JSON suivant : \n\n\n" + json.dumps(context) + "\n\n\n"},

            {"role": "system",
             "content": "Si vous identifiez plusieurs blocs répondant aux filtres de la question posée, indiquez le à "
                        "l'utilisateur pour lui donner la possibilité d'identifier la source qui l'intéresse parmi "
                        "toutes celles qui correspondent à sa recherche."},

            {"role": "system",
             "content": "Vous répondrez en formulant votre réponse en suivant le schéma JSON fourni en paramètre de "
                        "cet appel. Les identifiants de bloc attendus dans le tableau 'bloc_ids' sont ceux des blocs "
                        "de contexte dans lesquels vous avez trouvé la ou les informations permettant de répondre à "
                        "la question de l'utilisateur. La réponse doit être formulée respectueusement, "
                        "vous vous adressez à un expert du domaine juridico-immobilier. Citez en entier les clauses "
                        "ou extraits de clauses qui vous permettent de répondre. Citer les clauses que vous utilisez "
                        "est primordial : c'est votre tâche la plus importante. N'indiquez toutefois pas d'ids dans "
                        "votre réponse en langue naturelle. Nous leur réservons une utilisation purement système. "
                        "Vous pouvez également vous appuyer sur les messages précédents dans votre échange avec "
                        "l'utilisateur, mais seulement si la question le nécessite. Votre source d'information "
                        "principale pour répondre reste les blocs donnés en JSON."},

            {"role": "system",
             "content": "Pour faciliter l'accès aux sources que vous identifiez, il faudra formatter ces dernières en "
                        "markdown. Ainsi, commencez par indiquer la source dont est tiré l'élement vous présentez "
                        "juste avant de parler de celui-ci. Nous utilisons une notation custom, à savoir : "
                        "[label](source#0). 'label' sera remplacé par un entête de citation par notre front, vous ne "
                        "devez donc pas y mettre de contenu important. 'source#' est un élément fixe suivi du numéro du"
                        " bloc que vous citez. Ce schéma de markdown est " "nécessaire pour citer vos sources, faites "
                        "attention à ne pas l'oublier et à ne pas le rater."},

            {"role": "user", "content": current_question["content"]}
        ])

        # Vérification de la longueur du prompt avec son historique
        prompt_text = ""
        for prompt_elem in chat_history:
            prompt_text += prompt_elem["content"]

        llm_encoding = tiktoken.encoding_for_model("gpt-4")
        prompt_tokens = llm_encoding.encode(prompt_text)
        # with open("/tmp//txt_output/prompt_tokens.txt", "w") as verify_ouput:
        #     verify_ouput.write(prompt_text)
        # logger.info(f"#################### Prompt de {len(prompt_tokens)} tokens ####################")
        while len(prompt_tokens) > 128000:
            # Si le prompt est plus long que la fenêtre du modèle, on retire les plus vieux messages de l'historique
            chat_history.pop(0)
            prompt_text = ""
            for prompt_elem in chat_history:
                prompt_text += prompt_elem["content"]
            prompt_tokens = llm_encoding.encode(prompt_text)

        response_content, retry_count = None, 0
        while (not response_content) and (retry_count < 10):
            logger.info(f"Generate answer, call attempt {retry_count}")
            response = openai.chat.completions.create(
                model="gpt-4o-2024-08-06",
                response_format={"type": "json_object"},
                messages=chat_history,
                functions=functions
            )
            response_content = response.choices[0].message.content
            if response_content is None:
                response_content = response.choices[0].message.function_call.arguments
            retry_count += 1
            time.sleep(1)

        logger.info(f"Generate answer, model response : {response_content}")
        model_response = json.loads(response_content)
        return model_response
    except Exception:
        error_message = traceback.format_exc()
        logger.error("Error while requesting OpenAI API : " + error_message)
