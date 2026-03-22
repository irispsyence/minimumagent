import os
import argparse
import time
from prompts import system_prompt
from dotenv import load_dotenv
from google import genai
from google.genai import types
from call_function import available_functions, call_function

load_dotenv()
api_key = os.environ.get("GEMINI_API_KEY")

if api_key is None:
    raise RuntimeError("GEMINI_API_KEY environment variable not set. Check your .env file.")

def main():
    parser = argparse.ArgumentParser(description="Chatbot")
    parser.add_argument("user_prompt", type=str, help="User prompt")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
    args = parser.parse_args()

    messages = [types.Content(role="user", parts=[types.Part(text=args.user_prompt)])]
    client = genai.Client(api_key=api_key)

    while True:
        for _ in range(20):
            try:
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=messages,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=0,
                        tools=[available_functions]
                    )
                )
                break
            except Exception as e:
                if "429" in str(e) and attempt < 2:
                    print(f"Rate limited, retrying in 60s...")
                    time.sleep(60)
                else:
                    raise

        if response.usage_metadata is None:
            raise RuntimeError("API request failed, no usage metadata returned.")

        if args.verbose:
            print(f"User prompt: {args.user_prompt}")
            print(f"Prompt tokens: {response.usage_metadata.prompt_token_count}")
            print(f"Response tokens: {response.usage_metadata.candidates_token_count}")

        if response.function_calls:
            function_results = []
            for function_call in response.function_calls:
                function_call_result = call_function(function_call, verbose=args.verbose)
                if not function_call_result.parts:
                    raise Exception("Function call returned no parts")
                if function_call_result.parts[0].function_response is None:
                    raise Exception("Function call returned no function_response")
                if function_call_result.parts[0].function_response.response is None:
                    raise Exception("Function call returned no response data")
                function_results.append(function_call_result.parts[0])
                if args.verbose:
                    print(f"-> {function_call_result.parts[0].function_response.response}")
            messages.append(types.Content(role="model", parts=response.candidates[0].content.parts))
            messages.append(types.Content(role="user", parts=function_results))
        else:
            print(response.text)
            return

    print("Error: max iterations reached without a final response")
    exit(1)


if __name__ == "__main__":
    main()
