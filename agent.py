import os
import sys
import io
import re
import time
import json
import asyncio
import base64
import edge_tts
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from groq import Groq
import websockets

load_dotenv()
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

app = FastAPI()

class VetVoiceAgent:
    def __init__(self):
        self.llm_client = Groq(api_key=GROQ_API_KEY)
        self.is_awake = False
        self.current_language = "en"
        self.chat_history = []
        self.setup_system_prompt()
        
    def setup_system_prompt(self):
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
        self.chat_history = [{"role": "system", "content": sys_prompt}]

agent = VetVoiceAgent()


async def text_to_speech_stream(websocket: WebSocket, text: str, language: str, is_sleep: bool = False):
    clean_text = text.replace("*", "").replace("#", "")
    voices = {"en": "en-IN-NeerjaNeural", "te": "te-IN-ShrutiNeural", "hi": "hi-IN-SwaraNeural"}
    voice = voices.get(language, "en-IN-NeerjaNeural")
    
    communicate = edge_tts.Communicate(clean_text, voice, rate="+12%")
    audio_bytes = b""
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_bytes += chunk["data"]
            # To reduce latency, we could send chunk["data"] here immediately, 
            # but for simplicity we will send the full TTS byte array in one WebSocket frame
    
    audio_b64 = base64.b64encode(audio_bytes).decode('utf-8')
    await websocket.send_text(json.dumps({"type": "audio", "audio": audio_b64, "text": text, "is_sleep": is_sleep}))

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, lang: str = "en"):
    await websocket.accept()
    
    agent.current_language = lang
    agent.is_awake = True
    
    # Send initial greeting
    greetings = {
        "en": "Hello! I am Dr. Gopu. How can I help your animal today?",
        "te": "నమస్కారం! నేను డాక్టర్ గోపు. ఈ రోజు మీ జంతువుకు నేను ఎలా సహాయం చేయగలను?",
        "hi": "नमस्ते! मैं डॉक्टर गोपु हूँ। आज मैं आपके जानवर की कैसे मदद कर सकता हूँ?"
    }
    await text_to_speech_stream(websocket, greetings.get(lang, greetings["en"]), lang)
    
    # Connect to Deepgram Live WebSocket
    # Use nova-3 for Indian languages if supported, else default
    model = "nova-3" if lang in ["hi", "te"] else "nova-2"
    dg_url = f"wss://api.deepgram.com/v1/listen?endpointing=4000&language={lang}&model={model}&keepalive=true"
    if lang == "en":
        dg_url += "&keywords=cow:3&keywords=dog:2&keywords=cat:2&keywords=eating:2&keywords=vomiting:2&keywords=diarrhea:2&keywords=fever:2"
    
    try:
        async with websockets.connect(
            dg_url, additional_headers={"Authorization": f"Token {DEEPGRAM_API_KEY}"}
        ) as dg_socket:
            
            async def receive_from_frontend():
                try:
                    while True:
                        data = await websocket.receive()
                        if "bytes" in data:
                            # Forward raw audio chunk to Deepgram
                            if data["bytes"]:
                                await dg_socket.send(data["bytes"])
                        elif "text" in data:
                            # Parse text commands from frontend
                            pass
                            
                except WebSocketDisconnect:
                    print("Frontend disconnected.")
                except Exception as e:
                    print(f"Frontend receive error: {e}")

            async def receive_from_deepgram():
                try:
                    while True:
                        dg_msg = await dg_socket.recv()
                        dg_data = json.loads(dg_msg)
                        
                        if dg_data.get("is_final"):
                            alts = dg_data["channel"]["alternatives"]
                            transcript = alts[0]["transcript"] if alts else ""
                            if len(transcript.strip()) > 2:
                                print(f"[Heard]: {transcript}")
                                
                                clean_text = transcript.lower().strip()
                                
                                # Filter out common STT noise hallucinations
                                hallucinations = ["thanks for watching", "thank you for watching", "subscribe", "sous-titres", "amara.org", "please subscribe", "[music]", "(music)"]
                                if any(h == clean_text or clean_text.startswith(h) for h in hallucinations) or len(clean_text) < 2:
                                    continue
                                exact_bye = ["bye", "goodbye", "go to sleep", "thank you", "బై", "धन्यवाद"]
                                if any(b in clean_text for b in exact_bye):
                                    agent.is_awake = False
                                    bye_msg = "Okay, take care of your pet. Goodbye."
                                    print(f"\n[AI Reply]: {bye_msg}\n")
                                    await text_to_speech_stream(websocket, bye_msg, agent.current_language, is_sleep=True)
                                    continue
                                    
                                if not agent.is_awake:
                                    # Wait for wake word
                                    wake_words = ["gopu", "hey gopu", "hi gopu", "గోపు", "गोपु"]
                                    if any(w in clean_text for w in wake_words):
                                        agent.is_awake = True
                                        await websocket.send_text(json.dumps({
                                            "type": "wake_word_detected", 
                                            "text": transcript
                                        }))
                                else:
                                    # Send user text to frontend to display
                                    await websocket.send_text(json.dumps({
                                        "type": "transcript", 
                                        "text": transcript
                                    }))
                                    
                                    # Send to Groq for processing
                                    try:
                                        lang_names = {"en": "ENGLISH", "te": "TELUGU", "hi": "HINDI"}
                                        forced_lang = lang_names.get(agent.current_language, "ENGLISH")
                                        
                                        # Force translation at the very end of the user message (strongest LLM anchor)
                                        user_msg = transcript
                                        if forced_lang != "ENGLISH":
                                            user_msg += f"\n\n[CRITICAL: Reply ONLY in native {forced_lang} script. Do not use English.]"
                                        agent.chat_history.append({"role": "user", "content": user_msg})
                                        
                                        messages_to_send = agent.chat_history[-10:]
                                        dynamic_rule = f"KEEP YOUR REPLY VERY SHORT (1-3 SENTENCES MAX). ALWAYS SPEAK WITH WARMTH. PROVIDE ACTIONABLE ADVICE AND HOME REMEDIES. DO NOT ASK MORE THAN ONE QUESTION. DO NOT JUST SAY 'CONSULT A VET' WITHOUT GIVING ADVICE FIRST."
                                        messages_to_send.insert(1, {"role": "system", "content": dynamic_rule})
                                        
                                        completion = agent.llm_client.chat.completions.create(
                                            model="llama-3.3-70b-versatile",
                                            messages=messages_to_send,
                                            max_tokens=1000,
                                            temperature=0.4
                                        )
                                        reply_text = completion.choices[0].message.content
                                        agent.chat_history.append({"role": "assistant", "content": reply_text})
                                        
                                        print(f"\n[AI Reply]: {reply_text}\n")
                                        
                                        await text_to_speech_stream(websocket, reply_text, agent.current_language)
                                    except Exception as ai_err:
                                        print(f"AI Processing Error: {ai_err}")
                                        await text_to_speech_stream(websocket, "I am having trouble connecting to my brain. Please try again.", agent.current_language)
                                    
                except Exception as e:
                    print(f"Deepgram receive error: {e}")

            async def keep_alive():
                try:
                    while True:
                        await asyncio.sleep(8)
                        await dg_socket.send(json.dumps({"type": "KeepAlive"}))
                except Exception:
                    pass

            await asyncio.gather(receive_from_frontend(), receive_from_deepgram(), keep_alive())
            
    except Exception as e:
        print(f"Deepgram connection failed: {e}")

# Serve static files last so it doesn't intercept other routes
app.mount("/", StaticFiles(directory="voiceagent", html=True), name="static")

if __name__ == "__main__":
    print("Starting WebSocket Server on http://localhost:8080")
    uvicorn.run("agent:app", host="0.0.0.0", port=8080, reload=True)
