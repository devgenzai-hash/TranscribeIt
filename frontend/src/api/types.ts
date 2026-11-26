export interface UserOut {
  id: string
  email: string
  tier: string
  transcription_count: number
  total_minutes_used: number
  is_active: boolean
  created_at: string
}

export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type: string
}

export interface Segment {
  text: string
  start: number
  end: number
  speaker: string | null
  confidence: number | null
}

export interface TranscriptionResult {
  segments: Segment[]
  full_text: string
  language: string
  duration_seconds: number
}

export interface JobOut {
  id: string
  status: string
  progress: number
  source_type: string
  source_url: string | null
  original_filename: string | null
  language: string | null
  duration_seconds: number | null
  error_message: string | null
  created_at: string
  completed_at: string | null
  result?: TranscriptionResult | null
}

export interface JobListOut { items: JobOut[]; total: number; page: number; page_size: number }
export interface UsageOut {
  transcriptions_used: number
  transcriptions_limit: number
  minutes_used: number
  minutes_limit: number
}

export interface APIKeyOut {
  id: string; name: string; key_prefix: string; is_active: boolean
  created_at: string; last_used_at: string | null
}
export interface APIKeyCreateResponse extends APIKeyOut { key: string }

export interface SearchHit {
  text: string; score: number; job_id: string
  speaker: string | null; start_time: number; end_time: number
}

export interface ConversationOut {
  id: string; title: string | null; job_ids: string[] | null
  created_at: string; updated_at: string
}

export interface ChatMessageOut {
  id: string; role: string; content: string; created_at: string
}

export interface LLMConfigOut {
  provider: string; base_url: string | null; model: string
  temperature: number; max_tokens: number; has_api_key: boolean
}

export interface LLMProvidersOut { available: string[]; active: string }
