import os
from pydantic_ai import Agent
from pydantic_ai.models.google import GoogleModel
from app.schemas.symptom import SymptomExtraction
from app.agents.prompts import SYSTEM_PROMPT
from dotenv import load_dotenv

load_dotenv()

# Initialize Gemini 3 Flash
model = GoogleModel('gemini-3.1-pro-preview')

# Define the Agent
menopause_agent = Agent(
    model,
    output_type=SymptomExtraction, # Tells Gemini to follow our schema
    system_prompt=SYSTEM_PROMPT
)

async def test_run():
    test_speech = "Aiyoh, I feel so bloated today and cannot tahan the hot flush."
    print("Agent is thinking...")
    try:
        # Run the agent
        result = await menopause_agent.run(test_speech)
        
        # 1. Access the structured output
        print("\n--- AI EXTRACTION RESULT ---")
        print(f"Symptom: {result.output.symptom_name}")
        
        # 2. Access the Thought Signature (The "State")
        # In Gemini 3, this is found in the last message part of the response
        try:
            # We look at the 'response' object which contains the raw model messages
            last_msg_part = result.response.parts[-1]
            thought_sig = getattr(last_msg_part, 'thought_signature', None)
            
            if thought_sig:
                print(f"Thought Signature ($Sig_A$): {thought_sig[:15]}...")
            else:
                print("Thought Signature: Not generated for this turn.")
        except Exception:
            print("Thought Signature: Could not be parsed.")

    except Exception as e:
        print(f"Error occurred: {e}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(test_run())