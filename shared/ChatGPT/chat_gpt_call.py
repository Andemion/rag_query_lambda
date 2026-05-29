import openai
import os
import json


def call_2_gpt(logger, question, text, function, second_call=False, prompt_return="", retour=""):

    prompt = question + text

    if not second_call:
        messages = [
            {"role": "user", "content": prompt}
        ]
    else:
        messages = [
            {"role": "user", "content": prompt_return + "\n" + retour}
        ]

    openai.organization = os.getenv('OPENAI_ORGANIZATION')
    openai.api_key = os.getenv('OPENAI_API_KEY')
    openai.models.list()

    function_name = function[0]["name"]
    logger.info(f"Calling ChatGPT for {function_name}")

    response = openai.chat.completions.create(
        model=os.getenv('OPENAI_MODEL', 'gpt-4o'),
        response_format={"type": "json_object"},
        messages=messages,
        functions=function
    )

    if response.choices[0].message.function_call is not None:
        if response.choices[0].message.function_call.arguments is not None:
            try:
                return json.loads(response.choices[0].message.function_call.arguments)
            except:
                logger.info("impossible to serialize the GPT response.choices[0].message.function_call.arguments ")
                return {}

    elif response.choices[0].message.content is not None:
        try:
            return json.loads(response.choices[0].message.content)
        except:
            logger.info("impossible to serialize the GPT response.choices[0].message.content ")
            return {}
    else:
        return {}
