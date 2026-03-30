import requests
import time

BASE_URL = "http://127.0.0.1:8000"
# Use a consistent test UUID for Supabase
TEST_USER_ID = "00000000-0000-0000-0000-000000000001" 

def get_latest_session_id():
    response = requests.get(f"{BASE_URL}/sessions/{TEST_USER_ID}")
    if response.status_code == 200:
        sessions = response.json().get('sessions', [])
        if sessions:
            return sessions[0]['session_id']
    return None

def test_full_flow():
    # --- STEP 1: LOG VOICE SYMPTOM ---
    print("--- Testing Step 1: Uploading Voice Recording ---")
    
    # Check if you have a test audio file. 
    # If not, any small .wav or .mp3 file will do.
    audio_file_path = "test_audio.wav" 
    session_id = None
    
    try:
        with open(audio_file_path, "rb") as f:
            files = {"file": (audio_file_path, f, "audio/wav")}
            params = {"user_id": TEST_USER_ID}
            
            response = requests.post(f"{BASE_URL}/log-voice-symptom", params=params, files=files)
            print(f"Status: {response.status_code}")
            if response.status_code == 200:
                print(f"AI Extraction: {response.json().get('analysis')}\n")
                session_id = response.json().get('session_id')
            else:
                print(f"Error Body: {response.text}\n")
    except FileNotFoundError:
        print(f"Skipping Step 1: Please place a file named '{audio_file_path}' in this folder.\n")

    time.sleep(2) # Wait for Supabase to index

    if not session_id:
        session_id = get_latest_session_id()
        
    if not session_id:
        print("Error: No session_id found. Cannot perform step 2.")
        return

    # --- STEP 2: FOLLOW-UP (The Memory Test) ---
    print("--- Testing Step 2: Sending Follow-up ---")
    follow_up_data = {
        "session_id": session_id,
        "text": "Actually, I also felt quite sian and blur today."
    }
    
    # Note: We send this as query params based on our FastAPI definition
    response = requests.post(f"{BASE_URL}/update-symptom", params=follow_up_data)
    
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        print(f"Updated AI Result: {response.json().get('updated_analysis')}")
    else:
        print(f"Error: {response.text}")

def test_update():
    session_id = get_latest_session_id()
    if not session_id:
        print("Error: No session_id found.")
        return
        
    print("--- Sending Follow-up ---")
    follow_up_data = {
        "session_id": session_id,
        "text": "Also, I've been noticing it over the last 2-3 months. It's not very sudden, but my clothes are definitely tighter, especially around my waist. I haven't really changed my diet much, which is why it feels a bit frustrating."
    }
    
    # Note: We send this as query params based on our FastAPI definition
    response = requests.post(f"{BASE_URL}/update-symptom", params=follow_up_data)
    
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        print(f"Updated AI Result: {response.json().get('updated_analysis')}")
    else:
        print(f"Error: {response.text}")

def test_feel_better():
    session_id = get_latest_session_id()
    if not session_id:
        print("Error: No session_id found.")
        return
        
    print("--- Test: Feeling better ---")
    follow_up_data = {
        "session_id": session_id,
        "text": "I feel much better today, the headache is gone and I slept well."
    }
    
    # Note: We send this as query params based on our FastAPI definition
    response = requests.post(f"{BASE_URL}/update-symptom", params=follow_up_data)
    
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        print(f"Updated AI Result: {response.json().get('updated_analysis')}")
    else:
        print(f"Error: {response.text}")

if __name__ == "__main__":
    test_feel_better()