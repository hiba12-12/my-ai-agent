import os
import time
import argparse

from prompts import system_prompt
from dotenv import load_dotenv
from google import genai
from google.genai import types
from call_function import available_functions
from call_function import call_function

load_dotenv()

api_key = os.environ.get("GEMINI_API_KEY")

if api_key is None:
    raise RuntimeError("GEMINI_API_KEY not found in .env file")

client = genai.Client(api_key=api_key)

# CLI arguments
parser = argparse.ArgumentParser(description="Chatbot")
parser.add_argument("user_prompt", type=str, help="User prompt")
parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
args = parser.parse_args()

# Build messages
messages: list[types.Content] = [
    types.Content(
        role="user",
        parts=[types.Part(text=args.user_prompt)]
    )
]

response = None


# -----------------------------
# MAIN AGENT LOOP (NEW PART)
# -----------------------------
for _ in range(20):

    # Retry logic (kept from your code)
    response = None
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=messages,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    tools=[available_functions],
                    temperature=0,
                ),
            )
            break
        except Exception as e:
            print(f"[Attempt {attempt+1}] API Error: {e}")
            time.sleep(2)

    if response is None:
        raise RuntimeError("API request failed after retries")

    if response.usage_metadata is None:
        raise RuntimeError("Missing usage metadata")

    # -----------------------------
    # Add model candidates to memory
    # -----------------------------
    if response.candidates:
        for candidate in response.candidates:
            messages.append(candidate.content)

    function_results = []

    # -----------------------------
    # Handle function calls
    # -----------------------------
    if response.function_calls:
        for function_call in response.function_calls:
            function_call_result = call_function(
                function_call,
                verbose=args.verbose,
            )

            if not function_call_result.parts:
                raise RuntimeError("No parts returned from function call")

            function_response = function_call_result.parts[0].function_response

            if function_response is None or function_response.response is None:
                raise RuntimeError("Invalid function response")

            function_results.append(function_call_result.parts[0])

            if args.verbose:
                print(f"-> {function_response.response}")

        # send tool results back into conversation
        messages.append(
            types.Content(role="user", parts=function_results)
        )

        continue  # go next iteration

    # -----------------------------
    # FINAL RESPONSE (no function calls)
    # -----------------------------
    print(response.text)
    break

else:
    raise RuntimeError("Agent did not finish within 20 iterations")
