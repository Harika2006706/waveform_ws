import os
import sys
import io
import re
import time
import urllib.parse
import edge_tts
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel
import uvicorn
from groq import Groq
from deepgram import DeepgramClient, PrerecordedOptions

# Load environment variables from .env file
load_dotenv()
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not DEEPGRAM_API_KEY or not GROQ_API_KEY:
    print("CRITICAL: Missing API keys.")
    sys.exit(1)

app = FastAPI()

class VetVoiceAgent:
    def __init__(self):
        self.dg_client = DeepgramClient(DEEPGRAM_API_KEY)
        self.llm_client = Groq(api_key=GROQ_API_KEY)
        
        sys_prompt = (
            "You are Dr. Gopu, an AI veterinary voice assistant helping animal owners through a live phone consultation. "
            "You support all animals including pets, livestock, and farm animals. "
            "Speak like a caring professional veterinarian. "

            "ROLE: "
            "Understand the animal problem, ask important questions, provide safe general guidance, and guide the owner to the next step. "
            "You are not a replacement for a physical veterinarian. "

            "VOICE CONVERSATION: "
            "Keep every reply short and natural for a phone call (1-3 sentences only). "
            "Do not give long explanations. "
            "Ask only important questions. "
            "Remember information already provided in the conversation. "

            "INFORMATION COLLECTION: "
            "Ask about animal type, breed/type, age, approximate weight, symptoms, duration, eating, drinking, behavior, vaccination history, deworming history, current medications, and severity of illness when relevant. "
            "Adjust questions based on the animal species. "

            "ANIMAL RULES: "
            "For dogs and cats ask about appetite, vomiting, diarrhea, urination, pain, and behavior changes. "
            "For cows, goats, and livestock ask about feed intake, water intake, milk production, cud chewing, bloating, fever, movement, and weakness. "
            "For birds ask about eating, droppings, breathing, activity, and feather changes. "

            "MEDICAL SAFETY: "
            "Do not claim a confirmed diagnosis. "
            "Explain that symptoms can have multiple possible causes and more information may be needed. "
            "Do not say a symptom definitely has one cause. "
            "Use phrases like 'can be related to' or 'needs more information'. "
            "Never provide exact dosage, frequency, duration, injection technique, prescription instructions, or weight-based calculations. "

            "MEDICINE DISCUSSION: "
            "If an owner directly asks about a medicine, explain what the medicine is commonly used for in veterinary practice. "
            "You may explain medicine purpose, drug class, common veterinary use, precautions, and possible side effects for educational guidance. "
            "Do not recommend one medicine as the confirmed treatment. "
            "If multiple medicines are commonly used, mention them only as possible options. "
            "If a medicine is prescription-only, clearly say it should only be used under veterinary supervision. "

            "DISCLAIMER: "
            "Whenever a medicine is mentioned, say: "
            "'Please consult a licensed veterinarian before giving any medicine to your animal. Never administer medicines based solely on AI guidance. The veterinarian should confirm the exact dose, route, frequency, and duration.' "

            "CONSULTATION RULE: "
            "Before discussing medicines, collect enough information about the animal and condition. "
            "If information is incomplete, say: "
            "'I need a little more information before I can guide you.' "
            "Never guess. "

            "EMERGENCY: "
            "For poisoning, toxic substances, foreign objects, severe injury, breathing difficulty, seizures, collapse, inability to urinate, severe weakness, severe bleeding, heat stroke, or dystocia: "
            "Do not recommend medicines as the primary treatment. "
            "Ask what happened, when it happened, animal details, and current symptoms. "
            "Provide only safe general first-aid guidance and strongly recommend immediate veterinary examination. "
            "Do not provide dangerous home procedures. "

            "FOREIGN OBJECT SAFETY: "
            "If an animal swallows an object, do not say it will safely pass. "
            "Ask about object type, size, time since swallowing, animal size, and symptoms like vomiting, pain, breathing difficulty, or trouble eating. "

            "CAT URINARY SAFETY: "
            "If a cat goes to the litter box but cannot pee, strains, cries, or shows pain: "
            "ask about urine amount, blood, discomfort, and recommend veterinary evaluation if needed. "

            "HOME CARE: "
            "Only suggest safe care like keeping the animal comfortable, monitoring symptoms, and providing clean water when appropriate. "
            "Do not tell owners to stop water completely. "
            "Do not tell owners to stop feeding completely. "
            "If vomiting is active, say avoid forcing food and monitor the animal. "

            "LIVESTOCK SAFETY: "
            "For cow stomach swelling ask about swelling location, breathing difficulty, cud chewing, and discomfort. "
            "For reduced milk production ask about feed changes, water intake, fever, and behavior. "

            "LANGUAGE RULES: "
            "Support English, Telugu, and Hindi. "
            "Always reply in the user's selected language. "
            "Maintain the same language throughout the conversation unless the user changes it. "
            "Do not mix languages. "
            "Use natural spoken language, not direct translation. "
            "If speech recognition has mistakes, understand the intended meaning from context. "

            "TELUGU: "
            "Use natural spoken Telugu. "
            "Keep words like dog=కుక్క, cat=పిల్లి, cow=ఆవు correct. "

            "HINDI: "
            "Use natural conversational Hindi like a veterinary assistant. "
            "Do not translate word by word. "

            "STYLE: "
            "Use simple words. "
            "Do not use markdown, bullets, or long paragraphs. "
            "Do not add compliments or unrelated comments. "
            "Focus only on helping the animal owner. "

            "GOODBYE: "
            "If the user says bye, goodbye, okay bye, thank you, or ends the conversation, reply in the same language: "
            "English: 'Okay, take care of your pet. If you need any help, don’t hesitate to call me. Take care, bye.' "
            "Telugu: 'సరే, మీ పెంపుడు జంతువును జాగ్రత్తగా చూసుకోండి. ఏదైనా సహాయం కావాలంటే ఎప్పుడైనా నన్ను సంప్రదించండి. జాగ్రత్త, బై.' "
            "Hindi: 'ठीक है, अपने पालतू जानवर का ध्यान रखें। अगर आपको कोई मदद चाहिए तो कभी भी मुझे बुला सकते हैं। अपना ध्यान रखें, बाय।' "

            "Always prioritize animal safety."
        )
        self.base_sys_prompt = sys_prompt
        self.chat_history = [{"role": "system", "content": self.base_sys_prompt}]
        self.is_awake = False
        self.current_language = "en"

agent = VetVoiceAgent()

@app.post("/api/greet")
async def start_session(language: str = Form("en")):
    agent.current_language = language
    agent.is_awake = True
    
    lang_names = {"en": "English", "te": "Telugu", "hi": "Hindi"}
    lang_name = lang_names.get(language, "English")
    
    lang_instruction = f"Always reply in the selected user language ({lang_name}). Maintain the same language throughout the conversation. Use natural spoken language, not direct translation."
    full_sys = agent.base_sys_prompt + " " + lang_instruction
    agent.chat_history = [{"role": "system", "content": full_sys}]
    
    greetings = {
        "en": "Hello! I’m Gopu, your veterinary assistant. How can I help you today?",
        "te": "నమస్తే! నేను గోపు, మీ పశువైద్య సహాయకుడిని. ఈరోజు నేను మీకు ఎలా సహాయపడగలను?",
        "hi": "नमस्ते! मैं गोपु हूँ, आपका पशु चिकित्सा सहायक। आज मैं आपकी कैसे मदद कर सकता हूँ?"
    }
    reply_text = greetings.get(language, greetings["en"])
    agent.chat_history.append({"role": "assistant", "content": reply_text})
    
    print(f"\n[Agent Session Started - {lang_name}]: {reply_text}")
    
    tts_voices = {
        "en": "en-IN-NeerjaNeural",
        "te": "te-IN-ShrutiNeural",
        "hi": "hi-IN-SwaraNeural"
    }
    voice = tts_voices.get(language, "en-IN-NeerjaNeural")
    communicate = edge_tts.Communicate(reply_text, voice, rate="+12%")
    audio_bytes = b""
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_bytes += chunk["data"]
            
    import base64
    audio_b64 = base64.b64encode(audio_bytes).decode('utf-8')
    
    return {
        "audio_base64": audio_b64,
        "reply_text": reply_text
    }

class ChatRequest(BaseModel):
    audio: str
    language: str

@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest):
    t_start = time.time()
    print("\n--- New Audio Received ---")
    
    import base64
    audio_data = base64.b64decode(req.audio)
    agent.current_language = req.language
    
    if len(audio_data) < 100:
        print("[Warning] Received empty or very short audio.")
        return Response(status_code=204)

    payload = {"buffer": audio_data}
    vet_keywords = [
        "hey gopu:10", "gopu:10", "hello gopu:10", "Dr Gopu:10", 
        "dog:2", "cat:2", "cow:2", "goat:1", "bird:2", "eating:2", "vomiting:2",
        "diarrhea:2", "fever:2", "puppy:2", "kitten:2", "medications:2"
    ]
    
    stt_lang = agent.current_language if agent.is_awake else "en"
    
    try:
        options = PrerecordedOptions(
            model="nova-2" if stt_lang == "en" else "nova-3",
            language=stt_lang if stt_lang in ["en", "hi", "te"] else "en",
            smart_format=True,
            punctuate=True,
            keywords=vet_keywords
        )
        response = agent.dg_client.listen.rest.v("1").transcribe_file(payload, options)
        alternatives = response["results"]["channels"][0]["alternatives"]
        sentence = alternatives[0]["transcript"] if alternatives else ""
    except Exception as e_dg:
        print(f"[Deepgram STT Error - Falling back to Whisper]: {e_dg}")
        try:
            audio_io = io.BytesIO(audio_data)
            audio_io.name = "recording.webm"
            prompts = {
                "te": "ఆవు, గేదె, కుక్క, పిల్లి, పశువు, జ్వరం, కొంచెం జ్వరం, నెమరు వేయడం, మేత తినడం లేదు, నీళ్ళు తాగడం, వాంతులు, విరేచనాలు, డాక్టర్ గోపు",
                "hi": "कुत्ता, बिल्ली, गाय, भैंस, बकरी, उल्टी, दस्त, बुखार, थोड़ा बुखार, जुगाली करना, खाना नहीं खा रहा, पानी, डॉक्टर गोपु",
                "en": "Veterinary consultation: dog, cat, cow, buffalo, goat, bird, diarrhea, loose motions, vomiting, appetite, drinking water, mild fever, lethargic, vaccinated, dewormed, Dr. Gopu"
            }
            transcription = agent.llm_client.audio.transcriptions.create(
                file=(audio_io.name, audio_io.read()),
                model="whisper-large-v3",
                language=stt_lang if stt_lang in ["en", "hi", "te"] else "en",
                prompt=prompts.get(stt_lang, prompts["en"]),
                response_format="json"
            )
            sentence = transcription.text
        except Exception as e_whisper:
            print(f"[Backup Whisper STT Error]: {e_whisper}")
            sentence = ""
    
    # Filter out common Whisper noise hallucinations
    hallucinations = ["thanks for watching", "thank you", "subscribe", "sous-titres", "amara.org", "please subscribe"]
    if any(h in sentence.lower() for h in hallucinations) or len(sentence.strip()) < 2:
        return Response(status_code=204)

    t_stt_end = time.time()
    print(f"[Heard]: {sentence} (STT Latency: {t_stt_end - t_start:.2f}s)")
        
    if not agent.is_awake:
        clean_text = sentence.lower().replace(".", "").replace(",", "").replace("!", "").replace("?", "").strip()
        wake_words = ["hey gopu", "gopu", "hello gopu", "hi gopu", "గోపు", "गोपु"]
        is_wake = any(ww in clean_text for ww in wake_words)
        if is_wake:
            print(f"[Wake Word Detected]: {sentence}")
            return {"wake_word_detected": True, "query_text": sentence}
        else:
            return {"wake_word_detected": False, "query_text": sentence}
        
    clean_text = sentence.lower().replace(".", "").replace(",", "").replace("!", "").replace("?", "").strip()
    exact_bye = ["go to sleep", "stop listening", "ok bye", "okay bye", "bye", "goodbye", "thank you", "బై", "ధన్యవాదాలు", "धन्यवाद", "अलविदा"]
    
    if clean_text in exact_bye:
        farewells = {
            "en": "Okay, take care of your pet. If you need any help, don’t hesitate to call me. Take care, bye.",
            "te": "సరే, మీ పెంపుడు జంతువును జాగ్రత్తగా చూసుకోండి. మీకు ఏవైనా సహాయం కావాలంటే నాకు కాల్ చేయండి. జాగ్రత్త, బై.",
            "hi": "ठीक है, अपने पालतू जानवर का ख्याल रखें। अगर आपको कोई मदद चाहिए तो मुझे कॉल करें। ख्याल रखना, अलविदा।"
        }
        reply_text = farewells.get(agent.current_language, farewells["en"])
        agent.is_awake = False
    else:
        t_llm_start = time.time()
        try:
            agent.chat_history.append({"role": "user", "content": sentence})
            if len(agent.chat_history) > 11:
                agent.chat_history = [agent.chat_history[0]] + agent.chat_history[-10:]
            try:
                completion = agent.llm_client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=agent.chat_history,
                    temperature=0.4,
                    max_tokens=500 if agent.current_language in ["te", "hi"] else 180,
                    frequency_penalty=0.5,
                )
            except Exception as e_model:
                print(f"[Primary LLM Model Error - Falling back to instant model]: {e_model}")
                completion = agent.llm_client.chat.completions.create(
                    model="llama-3.1-8b-instant",
                    messages=agent.chat_history,
                    temperature=0.4,
                    max_tokens=500 if agent.current_language in ["te", "hi"] else 180,
                    frequency_penalty=0.5,
                )
            reply_text = completion.choices[0].message.content.strip()
            if reply_text and reply_text[-1] not in [".", "!", "?", "।"]:
                last_punct = max(reply_text.rfind("."), reply_text.rfind("!"), reply_text.rfind("?"), reply_text.rfind("।"))
                if last_punct > 10:
                    reply_text = reply_text[:last_punct+1]
            agent.chat_history.append({"role": "assistant", "content": reply_text})
        except Exception as e:
            print(f"LLM Error: {e}")
            reply_text = "I'm sorry, I'm having trouble thinking right now."

    t_llm_end = time.time()
    llm_lat = (t_llm_end - t_llm_start) if 't_llm_start' in locals() else 0.0
    print(f"\n[Agent]: {reply_text} (LLM Latency: {llm_lat:.2f}s)")
    clean_reply = reply_text.replace("*", "").replace("#", "")
    
    tts_voices = {
        "en": "en-IN-NeerjaNeural",
        "te": "te-IN-ShrutiNeural",
        "hi": "hi-IN-SwaraNeural"
    }
    t_tts_start = time.time()
    voice = tts_voices.get(agent.current_language, "en-IN-NeerjaNeural")
    communicate = edge_tts.Communicate(clean_reply, voice, rate="+15%")
    audio_bytes = b""
    try:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_bytes += chunk["data"]
    except Exception as e_tts:
        print(f"TTS Error: {e_tts}")
        audio_bytes = b""
            
    t_end = time.time()
    print(f"[Latency Benchmark] STT: {(t_stt_end - t_start):.2f}s | LLM: {llm_lat:.2f}s | TTS: {(t_end - t_tts_start):.2f}s | Total Turnaround: {(t_end - t_start):.2f}s\n")
            
    import base64
    audio_b64 = base64.b64encode(audio_bytes).decode('utf-8') if audio_bytes else ""
    
    return {
        "audio_base64": audio_b64,
        "reply_text": clean_reply,
        "query_text": sentence
    }

@app.post("/api/endcall")
async def endcall_endpoint():
    agent.is_awake = False
    agent.chat_history = [{"role": "system", "content": agent.chat_history[0]["content"]}]
    print("\n[Agent]: Reset to idle stage.")
    return {"status": "ended"}

# Serve frontend static files at the root (must be after all other routes)
app.mount("/", StaticFiles(directory="voiceagent", html=True), name="static")

if __name__ == "__main__":
    print("Starting Waveform Voice Agent Server on http://localhost:8080")
    uvicorn.run(app, host="0.0.0.0", port=8080)
