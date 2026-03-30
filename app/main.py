from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from typing import Optional
from fastapi.middleware.cors import CORSMiddleware
import shutil
import os
import json
import uuid
from app.services.voice_service import transcribe_audio
from app.agents.menopause_agent import menopause_agent
from supabase import create_client, Client
from dotenv import load_dotenv

from pydantic import TypeAdapter
from pydantic_ai.messages import ModelMessage

from app.schemas.symptom import ManualSymptomUpdate

load_dotenv()

app = FastAPI(title="Menopause AI Backend")

app.add_middleware(
    CORSMiddleware,
    # Allow requests from your frontend (Vite/React/Vue usually runs on 5173)
    # You can also use ["*"] to allow all origins during development.
    allow_origins=["*"], 
    allow_credentials=False,
    allow_methods=["*"],  # Allows all methods (GET, POST, PATCH, OPTIONS, etc.)
    allow_headers=["*"],  # Allows all headers
)

url: str = os.getenv("SUPABASE_URL")
key: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
supabase: Client = create_client(url, key)

messages_adapter = TypeAdapter(list[ModelMessage])

def serialize_pydantic_ai_messages(messages):
    from dataclasses import asdict
    def default_serializer(obj):
        if hasattr(obj, "isoformat"):
            return obj.isoformat()
        return str(obj)
    return json.loads(json.dumps([asdict(m) for m in messages], default=default_serializer))

def gen_temp_path(file: UploadFile):
    temp_path = f"temp_{file.filename}"
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return temp_path

@app.post("/log-voice-symptom")
async def log_voice_symptom(user_id: str, file: Optional[UploadFile] = None, text: Optional[str] = None):
    """Starts a NEW session, generating a unique session_id."""

    try:
        session_id = str(uuid.uuid4()) # Generate a unique session ID

        if file:
            temp_path = gen_temp_path(file)
            transcript = await transcribe_audio(temp_path)
            os.remove(temp_path)  # Clean up immediately after transcribing
        elif text:
            transcript = text
        else:
            raise HTTPException(status_code=400, detail="Must provide either file or text")
        print(f"transcript: {transcript}")
        result = await menopause_agent.run(transcript)
        
        # Save Symptom to DB with session_id and status
        supabase.table("symptoms").insert({
            "session_id": session_id,
            "user_id": user_id,
            "symptom_name": result.output.symptom_name,
            "severity": result.output.severity,
            "raw_summary": result.output.raw_summary,
            "is_regional": result.output.is_regional,
            "mood_tags": result.output.mood_tags,
            "status": "pending"  # Mark as pending until user approves
        }).execute()

        messages_json = serialize_pydantic_ai_messages(result.new_messages())
        
        supabase.table("ai_sessions").insert({
            "id": session_id,
            "user_id": user_id,
            "history": messages_json,
            "updated_at": "now()"
        }).execute()

        return {
            "session_id": session_id, 
            "transcript": transcript, 
            "analysis": result.output
        }
    finally:
        pass # cleaned up eagerly but keeping try-finally pattern


@app.post("/update-symptom")
async def update_symptom(session_id: str, file: Optional[UploadFile] = None, text: Optional[str] = None):
    """Updates a SPECIFIC session based on session_id instead of just user_id."""
    if file:
        temp_path = gen_temp_path(file)
        follow_up_text = await transcribe_audio(temp_path)
        os.remove(temp_path) # Clean up immediately
    elif text:
        follow_up_text = text
    else:
        raise HTTPException(status_code=400, detail="Must provide either file or text")

    print(f"follow_up_text: {follow_up_text}")
    # session_res = supabase.table("ai_sessions").select("history, user_id").eq("id", session_id).maybe_single().execute()
    # if not session_res or not session_res.data:
    #     raise HTTPException(status_code=404, detail="No session found")

    # raw_history = session_res.data['history']
    # valid_history = messages_adapter.validate_python(raw_history)
    # recent_history = valid_history[-4:] if len(valid_history) > 4 else valid_history

    latest_symptom_res = supabase.table("symptoms") \
        .select("id, symptom_name, severity, raw_summary, mood_tags, status") \
        .eq("session_id", session_id).execute()

    if not latest_symptom_res.data:
         raise HTTPException(status_code=404, detail="No symptom record found to update")
         
    current_state = latest_symptom_res.data[0]
    mood_tags = current_state.get('mood_tags', [])

    enriched_prompt = f"""
    CURRENT LOGGED STATE:
    - Symptoms: {current_state['symptom_name']}
    - Severity: {current_state['severity']}
    - Summary: {current_state['raw_summary']}
    - Mood Tags: {", ".join(mood_tags) if mood_tags else "None"}

    NEW USER UPDATE:
    "{follow_up_text}"

    INSTRUCTION: Merge the NEW USER UPDATE with the CURRENT LOGGED STATE. Output the CUMULATIVE state.
    """

    result = await menopause_agent.run(enriched_prompt)

    # Save new history to this specific session
    new_history = serialize_pydantic_ai_messages(result.all_messages())
    supabase.table("ai_sessions").update({"history": new_history}).eq("id", session_id).execute()

    # Overwrite the specific symptom entry
    supabase.table("symptoms").update({
        "symptom_name": result.output.symptom_name,
        "severity": result.output.severity,
        "raw_summary": result.output.raw_summary,
        "is_regional": result.output.is_regional,
        "mood_tags": result.output.mood_tags,
        "status": "pending" # If they update it, it might need re-approval
    }).eq("id", current_state['id']).execute()

    return {"updated_analysis": result.output}

@app.get("/sessions/{user_id}")
async def get_all_sessions(user_id: str):
    """Fetch all logging sessions for a specific user."""
    res = supabase.table("symptoms").select(
        "session_id, symptom_name, severity, raw_summary, mood_tags, status, logged_at"
    ).eq("user_id", user_id).order("logged_at", desc=True).execute()
    
    return {"sessions": res.data}


@app.get("/session/{session_id}")
async def get_session_details(session_id: str):
    """Fetch details of a single session to display for verification."""
    res = supabase.table("symptoms").select("*").eq("session_id", session_id).maybe_single().execute()
    
    if not res or not res.data:
        raise HTTPException(status_code=404, detail="Session not found")
        
    return {"session_data": res.data}


@app.post("/session/{session_id}/approve")
async def approve_session(session_id: str):
    """Marks a specific session as verified/approved by the user."""
    res = supabase.table("symptoms").update({"status": "approved"}).eq("session_id", session_id).execute()
    
    if not res.data:
         raise HTTPException(status_code=404, detail="Failed to approve. Session may not exist.")
         
    return {"message": "Session approved successfully", "status": "approved"}

@app.patch("/session/{session_id}/manual-update")
async def manual_update_symptom(session_id: str, update_data: ManualSymptomUpdate):
    """
    Manually update symptom fields from a UI form without using AI.
    Only provided fields will be updated.
    """
    
    # 1. Convert the Pydantic model to a dictionary, filtering out None values.
    # This way, if the user only updates severity, we don't overwrite symptoms with None.
    update_dict = {k: v for k, v in update_data.model_dump().items() if v is not None}
    
    if not update_dict:
        raise HTTPException(status_code=400, detail="No fields provided for update")
        
    # Optional: If they manually edit it, they are essentially reviewing it. 
    # You might want to automatically mark it as "approved" here.
    # update_dict["status"] = "approved" 
        
    # 2. Update the Supabase database
    res = supabase.table("symptoms").update(update_dict).eq("session_id", session_id).execute()
    
    if not res.data:
        raise HTTPException(status_code=404, detail="Session not found or update failed")
        
    return {
        "message": "Entry manually updated successfully", 
        "updated_data": res.data[0]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)