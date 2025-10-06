import React, { useState, useRef, useEffect } from 'react';
import { Mic, MicOff, Play, Pause, Volume2, VolumeX, Send, Loader2 } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import axios from 'axios';
import toast from 'react-hot-toast';

const VoiceChat = () => {
  const { user } = useAuth();
  const [isRecording, setIsRecording] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  // messages now stored inside chats
  const [chats, setChats] = useState([]);
  const [activeChatId, setActiveChatId] = useState(null);
  const [currentQuestion, setCurrentQuestion] = useState('');
  const [audioUrl, setAudioUrl] = useState(null);
  const [isMuted, setIsMuted] = useState(false);
  const [playingUrl, setPlayingUrl] = useState(null);
  
  const mediaRecorderRef = useRef(null);
  const audioRef = useRef(null);
  const chunksRef = useRef([]);
  const messagesEndRef = useRef(null);
  const activeChatIdRef = useRef(activeChatId);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };


  // Load chats from localStorage (per user) on mount / user change
  useEffect(() => {
    const userKey = `voice_chats_${user?.user_id || 'anon'}`;
    const anonKey = `voice_chats_anon`;
    try {
      // Prefer the user's key
      const rawUser = localStorage.getItem(userKey);
      if (rawUser) {
        console.debug('[VoiceChat] Loaded chats from user key', userKey);
        const parsed = JSON.parse(rawUser);
        setChats(parsed);
        if (parsed.length > 0) setActiveChatId(parsed[0].id);
        return;
      }

      // If no user-key data, fall back to anon key (preserves chats created before login)
      const rawAnon = localStorage.getItem(anonKey);
      if (rawAnon) {
        console.debug('[VoiceChat] Loaded chats from anon key', anonKey);
        const parsed = JSON.parse(rawAnon);
        setChats(parsed);
        if (parsed.length > 0) setActiveChatId(parsed[0].id);

        // If user is now logged in, migrate anon chats to the user key
        if (user?.user_id) {
          try {
            localStorage.setItem(userKey, JSON.stringify(parsed));
            localStorage.removeItem(anonKey);
            console.debug('[VoiceChat] Migrated anon chats to user key', userKey);
          } catch (e) {
            console.error('[VoiceChat] Failed to migrate anon chats to user key', e);
          }
        }

        return;
      }
    } catch (e) {
      console.error('Failed to load chats from storage', e);
    }

    // If no chats found anywhere, create an initial chat
    const initial = { id: Date.now().toString(), title: 'Chat 1', messages: [] };
    setChats([initial]);
    setActiveChatId(initial.id);
  }, [user]);

  // Persist chats to localStorage whenever they change
  useEffect(() => {
    const key = user?.user_id ? `voice_chats_${user.user_id}` : `voice_chats_anon`;
    try {
      localStorage.setItem(key, JSON.stringify(chats));
      console.debug('[VoiceChat] Saved chats to', key, chats.length, 'chats');
    } catch (e) {
      console.error('Failed to save chats to storage', e);
    }
  }, [chats, user]);

  // Helper to get current chat and its messages
  const currentChat = chats.find((c) => c.id === activeChatId) || null;
  const currentMessages = currentChat ? currentChat.messages : [];

  // Scroll when active chat messages change
  useEffect(() => {
    scrollToBottom();
  }, [activeChatId, currentMessages.length]);

  // Keep a ref copy of activeChatId to avoid stale closures in async handlers
  useEffect(() => {
    activeChatIdRef.current = activeChatId;
  }, [activeChatId]);

  const createNewChat = () => {
    const newChat = { id: Date.now().toString(), title: `Chat ${chats.length + 1}`, messages: [] };
    setChats((prev) => [newChat, ...prev]);
    setActiveChatId(newChat.id);
  };

  // Append one or more messages to the active chat in a single update to avoid race conditions
  const addMessagesToActive = (messageOrMessages) => {
    const messagesToAdd = Array.isArray(messageOrMessages) ? messageOrMessages : [messageOrMessages];

    const currentActiveId = activeChatIdRef.current;
    console.debug('[VoiceChat] addMessagesToActive called. activeChatId=', currentActiveId, 'messagesToAdd=', messagesToAdd);

    // If there's no active chat id at runtime, create one
    if (!currentActiveId) {
      const newChat = { id: Date.now().toString(), title: `Chat ${chats.length + 1}`, messages: messagesToAdd };
      setChats((prev) => [newChat, ...prev]);
      setActiveChatId(newChat.id);
      return;
    }

    // Append messages, but handle case where active id is not found in prevChats (e.g., after reload timing)
    setChats((prevChats) => {
      let found = false;
      const updated = prevChats.map((c) => {
        if (c.id === currentActiveId) {
          found = true;
          return { ...c, messages: [...c.messages, ...messagesToAdd] };
        }
        return c;
      });

      if (!found) {
        // If no match, append to first chat if present, otherwise create a new chat
        if (prevChats.length > 0) {
          const first = prevChats[0];
          const replaced = [{ ...first, messages: [...first.messages, ...messagesToAdd] }, ...prevChats.slice(1)];
          return replaced;
        }
        // create new
        const newChat = { id: Date.now().toString(), title: `Chat 1`, messages: messagesToAdd };
        setActiveChatId(newChat.id);
        return [newChat];
      }

      return updated;
    });

    // Log state shortly after update
    setTimeout(() => {
      try {
        const key = user?.user_id ? `voice_chats_${user.user_id}` : `voice_chats_anon`;
        const raw = localStorage.getItem(key);
        const parsed = raw ? JSON.parse(raw) : null;
        console.debug('[VoiceChat] post-add localStorage', key, parsed ? parsed.length : 0);
      } catch (e) {
        console.error('[VoiceChat] post-add debug error', e);
      }
    }, 100);
  };

  // Helper to safely format timestamps (accepts Date or ISO/string)
  const formatTimestamp = (ts) => {
    try {
      const d = ts instanceof Date ? ts : new Date(ts);
      if (isNaN(d.getTime())) return '';
      return d.toLocaleTimeString();
    } catch (e) {
      return '';
    }
  };

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;
      chunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = async () => {
        const audioBlob = new Blob(chunksRef.current, { type: 'audio/wav' });
        await processAudioQuestion(audioBlob);
        stream.getTracks().forEach(track => track.stop());
      };

      mediaRecorder.start();
      setIsRecording(true);
      toast.success('Recording started');
    } catch (error) {
      console.error('Error starting recording:', error);
      toast.error('Could not access microphone');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      toast.success('Recording stopped');
    }
  };

  const processAudioQuestion = async (audioBlob) => {
    try {
      setIsProcessing(true);
      
      const formData = new FormData();
      formData.append('audio_file', audioBlob, 'recording.wav');

      const response = await axios.post('/voice/upload-audio', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

  console.debug('[VoiceChat] /voice/upload-audio response:', response.data);
      const { answer, citations, confidence_score, audio_url, question_text } = response.data;

      if (!answer) {
        console.warn('[VoiceChat] No answer in response from /voice/upload-audio');
        toast.error('No answer returned from server');
      }

      // Add user question using transcription text from backend when available
      const userMessage = {
        id: Date.now(),
        type: 'user',
        content: question_text || 'Voice question',
        timestamp: new Date(),
      };

      // Add assistant response only when we have an answer
      if (answer) {
        const assistantMessage = {
          id: Date.now() + 1,
          type: 'assistant',
          content: answer,
          citations: citations,
          confidence: confidence_score,
          audioUrl: audio_url,
          timestamp: new Date(),
        };

        addMessagesToActive([userMessage, assistantMessage]);
      } else {
        // Only add the user message if no assistant answer
        addMessagesToActive(userMessage);
      }
      setAudioUrl(audio_url);
      
      toast.success('Question processed successfully');
    } catch (error) {
      console.error('Error processing audio:', error);
      toast.error('Failed to process audio question');
    } finally {
      setIsProcessing(false);
    }
  };

  const processTextQuestion = async () => {
    if (!currentQuestion.trim()) return;

    try {
      setIsProcessing(true);
      
      const response = await axios.post('/voice/process', {
        question: currentQuestion,
        generate_audio: true
      });

  console.debug('[VoiceChat] /voice/process response:', response.data);
      const { answer, citations, confidence_score, audio_url } = response.data;

      if (!answer) {
        console.warn('[VoiceChat] No answer in response from /voice/process');
        toast.error('No answer returned from server');
      }
      
      // Add user question
      const userMessage = {
        id: Date.now(),
        type: 'user',
        content: currentQuestion,
        timestamp: new Date(),
      };

      // Add assistant response only when we have an answer
      if (answer) {
        const assistantMessage = {
          id: Date.now() + 1,
          type: 'assistant',
          content: answer,
          citations: citations,
          confidence: confidence_score,
          audioUrl: audio_url,
          timestamp: new Date(),
        };

        addMessagesToActive([userMessage, assistantMessage]);
      } else {
        addMessagesToActive(userMessage);
      }
      setAudioUrl(audio_url);
      setCurrentQuestion('');
      
      toast.success('Question processed successfully');
    } catch (error) {
      console.error('Error processing question:', error);
      toast.error('Failed to process question');
    } finally {
      setIsProcessing(false);
    }
  };

  const playAudio = () => {
    // kept for backward compatibility: plays the global audioUrl
    playAudioForUrl(audioUrl);
  };

  const playAudioForUrl = (url) => {
    if (!url || !audioRef.current) return;

    // If already playing the same url, toggle pause
    if (isPlaying && playingUrl === url) {
      audioRef.current.pause();
      setIsPlaying(false);
      setPlayingUrl(null);
      return;
    }

    // If switching to a different url, update src
    try {
      if (audioRef.current.src !== url) {
        audioRef.current.src = url;
      }
    } catch (e) {
      // ignore
    }

    audioRef.current.play();
    setIsPlaying(true);
    setPlayingUrl(url);
  };

  // Speak assistant message using browser TTS when no audio file is available
  const speakMessage = (message) => {
    if (!message) return;

    const ttsId = `tts:${message.id}`;

    // If already speaking the same message, stop it
    if (isPlaying && playingUrl === ttsId && window.speechSynthesis.speaking) {
      window.speechSynthesis.cancel();
      setIsPlaying(false);
      setPlayingUrl(null);
      return;
    }

    // Stop any other audio playback (audio element)
    try {
      if (audioRef.current && !audioRef.current.paused) {
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
      }
      window.speechSynthesis.cancel();
    } catch (e) {
      // ignore
    }

    // Create utterance
    const utterance = new SpeechSynthesisUtterance(message.content || '');
    utterance.volume = isMuted ? 0 : 1;
    utterance.onend = () => {
      setIsPlaying(false);
      setPlayingUrl(null);
    };
    utterance.onerror = () => {
      setIsPlaying(false);
      setPlayingUrl(null);
    };

    setPlayingUrl(ttsId);
    setIsPlaying(true);
    window.speechSynthesis.speak(utterance);
  };

  const stopSpeaking = () => {
    try {
      window.speechSynthesis.cancel();
    } catch (e) {}
    setIsPlaying(false);
    setPlayingUrl(null);
  };

  const toggleMute = () => {
    const newMuted = !isMuted;
    setIsMuted(newMuted);

    // Apply to audio element
    if (audioRef.current) {
      try {
        audioRef.current.muted = newMuted;
      } catch (e) {}
    }

    // If currently speaking via TTS, restart utterance with new volume
    if (playingUrl && playingUrl.startsWith('tts:')) {
      const id = playingUrl.replace('tts:', '');
      const msg = currentMessages.find((m) => String(m.id) === String(id));
      if (msg) {
        // stop current and restart with updated volume
        try { window.speechSynthesis.cancel(); } catch (e) {}
        // small timeout to ensure cancel took effect
        setTimeout(() => speakMessage(msg), 100);
      }
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      processTextQuestion();
    }
  };

  return (
    <div className="w-full max-w-full p-6">
      <div className="card mb-6">
        <h1 className="text-2xl font-bold text-gradient mb-2">Voice FAQ Assistant</h1>
        <p className="text-gray-600">
          Ask questions about HR policies, IT help, or company information using voice or text.
        </p>
      </div>

      {/* Voice Recording Interface */}
      <div className="card mb-6">
        <div className="flex items-center justify-center space-x-4 mb-4">
          <button
            onClick={isRecording ? stopRecording : startRecording}
            disabled={isProcessing}
            className={`voice-recording ${isRecording ? 'recording' : ''} ${isProcessing ? 'processing' : ''}`}
          >
            {isProcessing ? (
              <Loader2 className="w-6 h-6 animate-spin" />
            ) : isRecording ? (
              <MicOff className="w-6 h-6" />
            ) : (
              <Mic className="w-6 h-6" />
            )}
          </button>
          
          {audioUrl && (
            <div className="flex items-center space-x-2">
              <button
                onClick={playAudio}
                className="btn-secondary flex items-center space-x-2"
              >
                {isPlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
                <span>{isPlaying ? 'Pause' : 'Play'}</span>
              </button>
              
              <button
                onClick={toggleMute}
                className="btn-secondary flex items-center space-x-2"
              >
                {isMuted ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
              </button>
            </div>
          )}
        </div>

        <div className="text-center">
          {isRecording && (
            <div className="text-red-600 font-medium animate-pulse">
              Recording... Click to stop
            </div>
          )}
          {isProcessing && (
            <div className="text-blue-600 font-medium">
              Processing your question...
            </div>
          )}
        </div>
      </div>

      {/* Text Input Interface */}
      <div className="card mb-6">
        <div className="flex space-x-2">
          <input
            type="text"
            value={currentQuestion}
            onChange={(e) => setCurrentQuestion(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Type your question here..."
            className="input-field flex-1"
            disabled={isProcessing}
          />
          <button
            onClick={processTextQuestion}
            disabled={isProcessing || !currentQuestion.trim()}
            className="btn-primary flex items-center space-x-2"
          >
            {isProcessing ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Send className="w-4 h-4" />
            )}
            <span>Send</span>
          </button>
        </div>
      </div>

      {/* Chat Messages */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold">Conversation History</h2>
          <div className="flex items-center space-x-3">
            <select
              value={activeChatId || ''}
              onChange={(e) => setActiveChatId(e.target.value)}
              className="input-field"
            >
              {chats.map((c) => (
                <option key={c.id} value={c.id}>{c.title}</option>
              ))}
            </select>
            <button onClick={createNewChat} className="btn-secondary">New Chat</button>
          </div>
        </div>

        {(!currentMessages || currentMessages.length === 0) ? (
          <div className="text-center py-8 text-gray-500">
            <Mic className="w-12 h-12 mx-auto mb-4 text-gray-300" />
            <p>Start by asking a question using voice or text!</p>
          </div>
        ) : (
          <div className="space-y-4 max-h-[720px] overflow-y-auto p-4">
            {currentMessages.map((message) => (
              <div
                key={message.id}
                className={`flex ${message.type === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`rounded-lg p-4 ${
                    message.type === 'user'
                      ? 'message-user'
                      : 'message-assistant'
                  }`}
                >
                  <div className="whitespace-pre-wrap">{message.content}</div>
                  
                  {message.type === 'assistant' && message.citations && message.citations.length > 0 && (
                    <div className="mt-3 space-y-2">
                      <div className="text-xs font-medium opacity-75">
                        Sources ({message.citations.length}):
                      </div>
                      {message.citations.map((citation, index) => (
                        <div key={index} className="message-citation">
                          <div className="font-medium">{citation.document_name}</div>
                          <div className="text-xs opacity-75">
                            Confidence: {(citation.confidence * 100).toFixed(1)}%
                          </div>
                          <div className="text-xs mt-1 opacity-75">
                            {citation.excerpt}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                  
                  {message.type === 'assistant' && message.confidence && (
                    <div className="mt-2 text-xs opacity-75">
                      Confidence: {(message.confidence * 100).toFixed(1)}%
                    </div>
                  )}
                  {/* Per-message audio controls: show for assistant messages even when no audioUrl (use TTS) */}
                  {message.type === 'assistant' && (
                    <div className="mt-3 flex items-center space-x-2">
                      <button
                        onClick={() => {
                          if (message.audioUrl) {
                            playAudioForUrl(message.audioUrl);
                          } else {
                            speakMessage(message);
                          }
                        }}
                        className="btn-secondary flex items-center space-x-2"
                      >
                        {(() => {
                          const ttsId = `tts:${message.id}`;
                          const playingThis = isPlaying && (playingUrl === message.audioUrl || playingUrl === ttsId);
                          return playingThis ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />;
                        })()}
                        <span>{(() => {
                          const ttsId = `tts:${message.id}`;
                          const playingThis = isPlaying && (playingUrl === message.audioUrl || playingUrl === ttsId);
                          return playingThis ? 'Pause' : 'Play';
                        })()}</span>
                      </button>

                      <button
                        onClick={toggleMute}
                        className="btn-secondary flex items-center space-x-2"
                      >
                        {isMuted ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
                        <span>{isMuted ? 'Unmute' : 'Mute'}</span>
                      </button>
                    </div>
                  )}
                  
                  <div className="text-xs opacity-50 mt-2">
                    {formatTimestamp(message.timestamp)}
                  </div>
                </div>
              </div>
            ))}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      

      {/* Hidden Audio Element */}
      <audio
        ref={audioRef}
        src={audioUrl}
        onEnded={() => {
          setIsPlaying(false);
          setPlayingUrl(null);
        }}
        onPlay={() => {
          setIsPlaying(true);
          try {
            setPlayingUrl(audioRef.current?.src || null);
          } catch (e) {
            // ignore
          }
        }}
        onPause={() => {
          setIsPlaying(false);
          setPlayingUrl(null);
        }}
      />
    </div>
  );
};

export default VoiceChat;
