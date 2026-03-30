import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

async def transcribe_audio(file_path: str) -> str:
    """
    Takes a local path to an audio file and returns the text transcript.
    """
    with open(file_path, "rb") as file:
        transcription = client.audio.transcriptions.create(
            file=file,
            model="whisper-large-v3-turbo",
            response_format="text",
            language="en" # Whisper handles Singlish best when set to English
        )
    return transcription