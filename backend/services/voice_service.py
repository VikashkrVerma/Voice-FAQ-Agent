import os
import logging
import asyncio
import tempfile
from typing import Optional, Dict, Any
import speech_recognition as sr
from gtts import gTTS
import google.generativeai as genai
import aiofiles
from pydub import AudioSegment
from pydub.playback import play
import io
import base64

logger = logging.getLogger(__name__)

class VoiceService:
    def __init__(self):
        self.gemini_api_key = "your_gemini_api_key_here"  # Replace with actual key or fetch from env
        self.recognizer = sr.Recognizer()
        # self.microphone = sr.Microphone()
        
        # Configure recognizer settings
        self.recognizer.energy_threshold = 300
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = 0.8
        self.recognizer.operation_timeout = None
        self.recognizer.phrase_threshold = 0.3
        self.recognizer.non_speaking_duration = 0.8
        
        # Audio settings
        self.sample_rate = 16000
        self.channels = 1
        self.audio_format = "wav"
        # Speech recognition language (e.g. 'en-US', 'en-IN')
        self.speech_language = os.environ.get('SPEECH_LANGUAGE', 'en-IN')
        
        # Initialize Gemini client if API key is available
        if self.gemini_api_key:
            genai.configure(api_key=self.gemini_api_key)
    
    async def speech_to_text(self, audio_file) -> str:
        """Convert speech audio to text using multiple fallback methods"""
        try:
            logger.info("Converting speech to text...")
            # Save uploaded audio to a temporary file using original extension if available
            orig_suffix = ".tmp"
            try:
                from pathlib import Path
                fname = getattr(audio_file, "filename", None)
                if fname:
                    ext = Path(fname).suffix
                    if ext:
                        orig_suffix = ext
            except Exception:
                orig_suffix = ".tmp"

            with tempfile.NamedTemporaryFile(delete=False, suffix=orig_suffix) as temp_orig:
                content = await audio_file.read()
                temp_orig.write(content)
                temp_orig_path = temp_orig.name

            # First attempt: try recognition on the original uploaded file (may preserve best quality)
            try:
                # Log audio properties for debugging
                try:
                    aud = AudioSegment.from_file(temp_orig_path)
                    duration = len(aud) / 1000.0
                    logger.info(f"Uploaded audio duration={duration}s, channels={aud.channels}, frame_rate={aud.frame_rate}")
                except Exception:
                    duration = None

                # Try recognition on original file first
                try:
                    text = await self._google_transcribe(temp_orig_path)
                    if text and text.strip() and len(text.strip()) > 2:
                        logger.info("Successfully transcribed using Google on original file")
                        return text.strip()
                except Exception as e:
                    logger.warning(f"Google Speech on original file failed: {str(e)}")

                # If original recognition failed or returned very short result, convert/resample and retry
                temp_wav_path = None
                try:
                    audio = AudioSegment.from_file(temp_orig_path)
                    audio = audio.set_frame_rate(self.sample_rate)
                    audio = audio.set_channels(self.channels)
                    audio = audio.set_sample_width(2)  # 16-bit

                    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as temp_wav:
                        temp_wav_path = temp_wav.name
                    audio.export(temp_wav_path, format="wav")

                    # Retry transcription on converted WAV
                    try:
                        text = await self._google_transcribe(temp_wav_path)
                        if text and text.strip():
                            logger.info("Successfully transcribed after conversion to WAV")
                            return text.strip()
                    except Exception as e:
                        logger.warning(f"Google Speech after conversion failed: {str(e)}")

                    # Offline fallback
                    try:
                        text = await self._offline_transcribe(temp_wav_path)
                        if text and text.strip():
                            logger.info("Successfully transcribed using offline recognition after conversion")
                            return text.strip()
                    except Exception as e:
                        logger.warning(f"Offline recognition after conversion failed: {str(e)}")

                    raise Exception("All speech recognition methods failed after conversion")
                finally:
                    if temp_wav_path and os.path.exists(temp_wav_path):
                        try:
                            os.unlink(temp_wav_path)
                        except Exception:
                            pass
            finally:
                # Clean up original uploaded temp file
                try:
                    if os.path.exists(temp_orig_path):
                        os.unlink(temp_orig_path)
                except Exception:
                    pass
                
        except Exception as e:
            logger.error(f"Error in speech to text conversion: {str(e)}")
            raise ValueError(f"Could not convert speech to text: {str(e)}")
    
    async def _gemini_transcribe(self, audio_file_path: str) -> str:
        """Transcribe audio using Gemini (if supported)"""
        try:
            # Note: Gemini doesn't have direct audio transcription
            # This is a placeholder for future implementation
            raise NotImplementedError("Gemini audio transcription not yet implemented")
        except Exception as e:
            logger.error(f"Gemini transcription error: {str(e)}")
            raise
    
    async def _google_transcribe(self, audio_file_path: str) -> str:
        """Transcribe audio using Google Speech Recognition"""
        try:
            with sr.AudioFile(audio_file_path) as source:
                audio = self.recognizer.record(source)
            
            # Use Google Speech Recognition with configured language
            text = self.recognizer.recognize_google(audio, language=self.speech_language)
            return text
        except Exception as e:
            logger.error(f"Google transcription error: {str(e)}")
            raise
    
    async def _offline_transcribe(self, audio_file_path: str) -> str:
        """Transcribe audio using offline recognition (if available)"""
        try:
            with sr.AudioFile(audio_file_path) as source:
                audio = self.recognizer.record(source)
            
            # Try offline recognition (requires additional setup)
            text = self.recognizer.recognize_sphinx(audio)
            return text
        except Exception as e:
            logger.error(f"Offline transcription error: {str(e)}")
            raise
    
    async def text_to_speech(self, text: str, voice: str = "en") -> str:
        """Convert text to speech and return audio file URL"""
        try:
            logger.info(f"Converting text to speech: {text[:50]}...")
            
            # Clean and prepare text for TTS
            clean_text = self._clean_text_for_tts(text)
            
            # Generate audio using gTTS
            tts = gTTS(text=clean_text, lang=voice, slow=False)
            
            # Save to temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as temp_file:
                tts.save(temp_file.name)
                temp_file_path = temp_file.name
            
            # Convert to base64 for web delivery
            with open(temp_file_path, "rb") as audio_file:
                audio_data = audio_file.read()
                audio_base64 = base64.b64encode(audio_data).decode('utf-8')
            
            # Clean up temporary file
            os.unlink(temp_file_path)
            
            # Return data URL
            audio_url = f"data:audio/mp3;base64,{audio_base64}"
            
            logger.info("Successfully generated speech audio")
            return audio_url
            
        except Exception as e:
            logger.error(f"Error in text to speech conversion: {str(e)}")
            raise ValueError(f"Could not convert text to speech: {str(e)}")
    
    def _clean_text_for_tts(self, text: str) -> str:
        """Clean text for better TTS output"""
        try:
            # Remove citations and references
            import re
            
            # Remove citation markers like [1], (1), etc.
            text = re.sub(r'\[[\d,\s]+\]', '', text)
            text = re.sub(r'\([\d,\s]+\)', '', text)
            
            # Remove URLs
            text = re.sub(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', '', text)
            
            # Remove extra whitespace
            text = re.sub(r'\s+', ' ', text)
            
            # Limit length for voice interaction
            if len(text) > 500:
                text = text[:500] + "..."
            
            return text.strip()
            
        except Exception as e:
            logger.error(f"Error cleaning text: {str(e)}")
            return text
    
    async def process_audio_file(self, audio_file, target_format: str = "wav") -> str:
        """Process and convert audio file to target format"""
        try:
            # Save uploaded audio to temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix=".tmp") as temp_file:
                content = await audio_file.read()
                temp_file.write(content)
                temp_file_path = temp_file.name
            
            try:
                # Load audio with pydub
                audio = AudioSegment.from_file(temp_file_path)
                
                # Convert to target format
                if target_format.lower() == "wav":
                    audio = audio.set_frame_rate(self.sample_rate)
                    audio = audio.set_channels(self.channels)
                    audio = audio.set_sample_width(2)  # 16-bit
                
                # Save processed audio
                processed_path = temp_file_path.replace(".tmp", f".{target_format}")
                audio.export(processed_path, format=target_format)
                
                return processed_path
                
            finally:
                # Clean up original temporary file
                if os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)
                
        except Exception as e:
            logger.error(f"Error processing audio file: {str(e)}")
            raise
    
    async def get_audio_duration(self, audio_file_path: str) -> float:
        """Get duration of audio file in seconds"""
        try:
            audio = AudioSegment.from_file(audio_file_path)
            return len(audio) / 1000.0  # Convert milliseconds to seconds
        except Exception as e:
            logger.error(f"Error getting audio duration: {str(e)}")
            return 0.0
    
    def health_check(self) -> Dict[str, Any]:
        """Check the health of the voice service (no mic required)"""
        try:
            return {
                "status": "healthy",
                "microphone": "not_required",
                "gemini_speech": "available" if self.gemini_api_key else "not_configured",
                "google_speech": "available",
                "offline_recognition": "available"
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e)
            }