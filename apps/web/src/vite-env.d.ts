/// <reference types="vite/client" />

// Extended DOM types for Web Speech API and Permissions API

interface Window {
  SpeechRecognition: SpeechRecognitionApiConstructor;
  webkitSpeechRecognition: SpeechRecognitionApiConstructor;
  speechSynthesis: SpeechSynthesis;
}

interface Navigator {
  permissions: Permissions;
}

interface Permissions {
  query(options: PermissionQuery): Promise<PermissionStatus>;
}

interface PermissionQuery {
  name: PermissionName;
}

interface PermissionStatus extends EventTarget {
  state: PermissionState;
  onchange: ((this: PermissionStatus, ev: PermissionStatusEvent) => void) | null;
}

interface SpeechSynthesis {
  speak(utterance: SpeechSynthesisUtterance): void;
  cancel(): void;
  getVoices(): SpeechSynthesisVoice[];
  paused: boolean;
  speaking: boolean;
}

interface SpeechSynthesisVoice {
  voiceURI: string;
  name: string;
  lang: string;
  localService: boolean;
  default: boolean;
}

interface SpeechRecognitionApiConstructor {
  new (): SpeechRecognitionApi;
}

interface SpeechRecognitionApi {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  start(): void;
  stop(): void;
  onresult: (e: SpeechRecognitionEvent) => void;
  onerror: (e: SpeechRecognitionErrorEvent) => void;
  onend: () => void;
}

interface SpeechRecognitionEvent extends Event {
  results: SpeechRecognitionResultList;
}

interface SpeechRecognitionErrorEvent extends Event {
  error: string;
  message?: string;
}

interface SpeechRecognitionResultList {
  readonly length: number;
  item(index: number): SpeechRecognitionResult;
  [index: number]: SpeechRecognitionResult;
}

interface SpeechRecognitionResult {
  readonly length: number;
  item(index: number): SpeechRecognitionAlternative;
  [index: number]: SpeechRecognitionAlternative;
  isFinal: boolean;
}

interface SpeechRecognitionAlternative {
  transcript: string;
  confidence: number;
}

type PermissionName = 'microphone' | 'camera' | 'clipboard-read' | 'clipboard-write';
type PermissionState = 'granted' | 'denied' | 'prompt';

interface PermissionStatusEvent extends Event {
  readonly state: PermissionState;
}

interface SpeechSynthesisUtterance extends EventTarget {
  text: string;
  lang: string;
  rate: number;
  pitch: number;
  volume: number;
  onend: ((this: SpeechSynthesisUtterance, ev: Event) => void) | null;
}

interface SpeechSynthesisUtteranceEvent extends Event {
  readonly error: DOMException;
}
