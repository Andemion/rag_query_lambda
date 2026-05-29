import copy
import re

from shared.AWS.service_opensearch import OpensearchClient
from tools.service_openai import *


def send_response(status_code, body):
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json'
        },
        'body': json.dumps(body)
    }


def process_query(logger: logging.Logger,
                  opensearch_client: OpensearchClient,
                  collection_id: str,
                  chat_history: list,
                  current_filters: list):
    ######
    # Générer un vecteur de requête
    ###
    # Generate document generalist vector part using generalist LLM embedding model

    logger.info(f"Analyzing question with the LLM...")
    question_vector, search_filters, show_filters = gpt_analyse_question(logger, chat_history[-1], current_filters)
    search_limit = 50

    search_payload_base = {
        "_source": ["metadata", "page_number", "text", "type", "bucket", "fileS3Id"],
        "size": search_limit,
        "query": {
            "knn": {
                "vector_field": {
                    "vector": question_vector,
                    "k": 200,
                    "filter": {
                        "bool": {
                            "must": [
                                {
                                    "term": {
                                        "collection_id": collection_id
                                    }
                                }
                            ]
                        }
                    }
                }
            }
        }
    }

    search_payload = copy.deepcopy(search_payload_base)

    metadata_nature_filters = []
    other_filters = []

    for filter_dict in search_filters:
        if 'match' in filter_dict and 'metadata.nature' in filter_dict['match']:
            metadata_nature_filters.append(filter_dict)
        else:
            other_filters.append(filter_dict)

    if len(metadata_nature_filters) > 1:
        search_payload['query']['knn']['vector_field']['filter']['bool']['must'] += other_filters
        search_payload['query']['knn']['vector_field']['filter']['bool']['should'] = metadata_nature_filters
        search_payload['query']['knn']['vector_field']['filter']['bool']['minimum_should_match'] = 1
    else:
        search_payload['query']['knn']['vector_field']['filter']['bool']['must'] += search_filters

    ######
    # Faire la recherche vectorielle et générer la réponse
    results = opensearch_client.execute_opensearch_search_query(search_payload)

    if not results and search_filters:
        logging.info(f"Filtered search gave no result, retrying with vector only...")
        search_payload = copy.deepcopy(search_payload_base)
        results = opensearch_client.execute_opensearch_search_query(search_payload)

    if not results:
        if len(show_filters) < 2:
            response_body = {
                "response": f"Je n'ai trouvé aucun contenu répondant à votre question. J'ai effectué ma recherche en "
                            f"utilisant le critère de filtre suivant : {show_filters[0]}. \nÊtes-vous certain de son "
                            f"orthographe ?"
            }
        else:
            show_str = ""
            for show_value in show_filters:
                show_str += show_value + ", "

            response_body = {
                "response": f"Je n'ai trouvé aucun contenu répondant à votre question. J'ai effectué ma recherche en "
                            f"utilisant les critères de filtre suivants : "
                            + show_str[:-2] +
                            ". \nÊtes-vous certain de leur orthographe ?",
                "current_filters": json.dumps(search_filters),
                "sources": {}
            }

        logger.info(f"Query answered with no sources found in Opensearch. Response sent : {response_body}")
        return send_response(200, response_body)

    context = []
    temp_id_to_source = {}
    for hit, temp_bloc_id in zip(results, range(search_limit)):
        s3_id = hit["_source"]["fileS3Id"]
        bucket = hit["_source"]["bucket"]
        page_id = hit["_source"]["page_number"]
        block_content = hit["_source"]["text"]
        metadata = json.dumps(hit["_source"]["metadata"])

        temp_id_to_source[str(temp_bloc_id)] = {"page_id": page_id, "s3_id": s3_id, "bucket_name": bucket}
        if "dateSignature" in metadata and hit["_source"]["metadata"]["dateSignature"]:
            temp_id_to_source[str(temp_bloc_id)]["date_signature"] = hit["_source"]["metadata"]["dateSignature"]

        context_bloc = {"bloc_id": temp_bloc_id, "file_id": s3_id, "bloc_content": block_content, 'meatadata': metadata}
        context.append(context_bloc)

    ######
    # Envoyer la question et son contexte au modèle pour générer la réponse
    logger.info("Generating answer with the LLM...")
    call_response = gpt_generate_answer(logger, context, chat_history)

    # Got an error with call to OpenAI
    if isinstance(call_response, str):
        logger.error("Error from OpenAI : " + call_response)
        return send_response(500, {"message": call_response})

    logger.debug(f"Known sources : {len(temp_id_to_source.keys())}")
    logger.debug(
        f"Model identified sources : {len(call_response['bloc_ids']) if 'bloc_ids' in call_response else 'None'}")
    logger.debug(f"Context :")
    for elem in context:
        print(elem)
    final_sources = {source_id: temp_id_to_source[str(source_id)] for source_id in call_response["bloc_ids"]
                     if int(source_id) in range(search_limit)}
    logger.debug(f"Selected context blocks : {call_response['bloc_ids']}")

    # Préparer la réponse à envoyer
    # Replace each occurrence of "[source#\d+?]" with "[label](source#\d+?)" with the same source number
    response_text = re.sub(r'\[source#(\d+?)\]', r'[label](source#\1)', call_response["response"])

    response_data = {
        "response": response_text,  # Convertir en chaîne pour l'envoi,
        "current_filters": json.dumps(search_filters),
        "sources": final_sources
    }

    logger.info(f"Query call completed with response : {response_data}")
    return send_response(200, response_data)
