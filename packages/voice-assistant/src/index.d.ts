// Types from section 6 of the plan (the package itself is plain JavaScript, so this file is for editors and TypeScript users).
export type VoiceState = 'off' | 'requesting_permission' | 'listening' | 'processing' | 'speaking' | 'interrupted' | 'error';
export interface VoiceCommand { text: string; language: string; isFinal: boolean; timestamp: number }
export interface VoiceResponse { text: string; shouldSpeak?: boolean; resumeListening?: boolean; metadata?: Record<string, unknown> }
export interface VoiceAssistantAdapter { handleCommand(command: VoiceCommand, signal: AbortSignal): Promise<VoiceResponse> }
export interface VoiceAssistantConfig { language: string; continuousListening: boolean; showTranscript: boolean; draggable: boolean;
  interruptOnButtonClick: boolean; autoSpeakResponses: boolean; maxCommandDurationMs: number; silenceTimeoutMs: number }
export interface VoiceAssistantSnapshot { state: VoiceState; transcript: string; audioLevel: number; error?: string }
