import os
import json

from mistralai import Mistral


def call_2_mistral(logger, question, text, function, second_call=False, prompt_return="", retour=""):

    prompt = question + text

    if not second_call:
        messages = [
            {"role": "user", "content": prompt}
        ]
    else:
        messages = [
            {"role": "user", "content": prompt_return + "\n" + retour}
        ]

    fucntion_name = function[0]["name"]

    tools = [
        {
            "type": "function",
            "function": {
                "name": fucntion_name,
                "description": "Call for " + fucntion_name,
                "parameters": function[0]["parameters"],
            },
        },
    ]

    api_key = os.getenv("MISTRAL_API_KEY")
    client = Mistral(api_key=api_key)

    logger.info(f"Calling Mistral for {fucntion_name} ")

    chat_response = client.chat.complete(
        model=os.getenv("MISTRALAI_MODEL", "open-codestral-mamba"),
        messages=messages,
        tools=tools,
        tool_choice="any",
    )

    if chat_response.choices[0].message.tool_calls[0].function.arguments is not None:
        try:
            return json.loads(chat_response.choices[0].message.tool_calls[0].function.arguments)
        except:
            logger.info("impossible to serialize the MISTRAL response.choices[0].message.tool_calls[0].function.arguments ")
            return {}
    else:
        return {}
