// Mock API layer for local development without backend
import type {
  APIKeyOut,
  ChatMessageOut,
  ConversationOut,
  JobListOut,
  JobOut,
  LLMConfigOut,
  LLMProvidersOut,
  SearchHit,
  TokenPair,
  UsageOut,
  UserOut,
} from './types'

export const MOCK_MODE = import.meta.env.VITE_MOCK_MODE === 'true'

export const SUPERUSER: UserOut = {
  id: 'su-00000000-0000-0000-0000-000000000001',
  email: 'admin@transcribeit.local',
  tier: 'enterprise',
  transcription_count: 42,
  total_minutes_used: 320.5,
  is_active: true,
  created_at: '2025-01-01T00:00:00Z',
}

const MOCK_TOKENS: TokenPair = {
  access_token: 'mock-access-token',
  refresh_token: 'mock-refresh-token',
  token_type: 'bearer',
}

const MOCK_USAGE: UsageOut = {
  transcriptions_used: 42,
  transcriptions_limit: 1000,
  minutes_used: 320.5,
  minutes_limit: 5000,
}

const MOCK_JOBS: JobOut[] = [
  {
    id: 'job-001',
    status: 'completed',
    progress: 100,
    source_type: 'upload',
    source_url: null,
    original_filename: 'meeting-notes.mp3',
    language: 'en',
    duration_seconds: 1823,
    error_message: null,
    created_at: '2025-05-28T10:30:00Z',
    completed_at: '2025-05-28T10:35:00Z',
    result: {
      segments: [
        { text: 'Welcome everyone to the standup meeting.', start: 0, end: 3.5, speaker: 'Speaker 1', confidence: 0.95 },
        { text: 'Let me share my updates from yesterday.', start: 3.5, end: 6.2, speaker: 'Speaker 2', confidence: 0.92 },
        { text: 'I finished the API integration work and started on the frontend components.', start: 6.2, end: 10.1, speaker: 'Speaker 2', confidence: 0.89 },
      ],
      full_text: 'Welcome everyone to the standup meeting. Let me share my updates from yesterday. I finished the API integration work and started on the frontend components.',
      language: 'en',
      duration_seconds: 1823,
    },
  },
  {
    id: 'job-002',
    status: 'completed',
    progress: 100,
    source_type: 'youtube',
    source_url: 'https://youtube.com/watch?v=example',
    original_filename: null,
    language: 'en',
    duration_seconds: 612,
    error_message: null,
    created_at: '2025-05-27T14:00:00Z',
    completed_at: '2025-05-27T14:02:00Z',
    result: {
      segments: [
        { text: 'Today we are going to talk about machine learning.', start: 0, end: 4.0, speaker: null, confidence: 0.97 },
        { text: 'Specifically deep learning architectures and their applications.', start: 4.0, end: 8.5, speaker: null, confidence: 0.94 },
      ],
      full_text: 'Today we are going to talk about machine learning. Specifically deep learning architectures and their applications.',
      language: 'en',
      duration_seconds: 612,
    },
  },
  {
    id: 'job-003',
    status: 'processing',
    progress: 65,
    source_type: 'upload',
    source_url: null,
    original_filename: 'podcast-ep42.wav',
    language: null,
    duration_seconds: null,
    error_message: null,
    created_at: '2025-05-29T09:00:00Z',
    completed_at: null,
    result: null,
  },
  {
    id: 'job-004',
    status: 'failed',
    progress: 30,
    source_type: 'upload',
    source_url: null,
    original_filename: 'corrupted-file.mp3',
    language: null,
    duration_seconds: null,
    error_message: 'Audio file is corrupted or unsupported format',
    created_at: '2025-05-26T16:00:00Z',
    completed_at: null,
    result: null,
  },
]

const MOCK_JOB_LIST: JobListOut = {
  items: MOCK_JOBS,
  total: MOCK_JOBS.length,
  page: 1,
  page_size: 10,
}

const MOCK_API_KEYS: APIKeyOut[] = [
  { id: 'key-001', name: 'Production App', key_prefix: 'ti_prod_abc1', is_active: true, created_at: '2025-03-01T00:00:00Z', last_used_at: '2025-05-29T12:00:00Z' },
  { id: 'key-002', name: 'Dev Testing', key_prefix: 'ti_dev_xyz9', is_active: true, created_at: '2025-04-15T00:00:00Z', last_used_at: '2025-05-28T08:00:00Z' },
  { id: 'key-003', name: 'Old Integration', key_prefix: 'ti_old_qrs4', is_active: false, created_at: '2025-01-10T00:00:00Z', last_used_at: '2025-02-20T00:00:00Z' },
]

const MOCK_CONVERSATIONS: ConversationOut[] = [
  { id: 'conv-001', title: 'Meeting summary discussion', job_ids: ['job-001'], created_at: '2025-05-28T11:00:00Z', updated_at: '2025-05-28T11:30:00Z' },
  { id: 'conv-002', title: 'ML lecture questions', job_ids: ['job-002'], created_at: '2025-05-27T15:00:00Z', updated_at: '2025-05-27T15:20:00Z' },
]

const MOCK_MESSAGES: ChatMessageOut[] = [
  { id: 'msg-001', role: 'user', content: 'Summarize the meeting notes', created_at: '2025-05-28T11:00:00Z' },
  { id: 'msg-002', role: 'assistant', content: 'The meeting covered three main topics: 1) API integration was completed, 2) Frontend components are in progress, 3) Deployment is planned for next week.', created_at: '2025-05-28T11:00:05Z' },
]

const MOCK_SEARCH_HITS: SearchHit[] = [
  { text: 'Welcome everyone to the standup meeting.', score: 0.95, job_id: 'job-001', speaker: 'Speaker 1', start_time: 0, end_time: 3.5 },
  { text: 'I finished the API integration work and started on the frontend components.', score: 0.82, job_id: 'job-001', speaker: 'Speaker 2', start_time: 6.2, end_time: 10.1 },
]

const MOCK_LLM_CONFIG: LLMConfigOut = {
  provider: 'openai',
  base_url: 'https://api.openai.com/v1',
  model: 'gpt-4o-mini',
  temperature: 0.7,
  max_tokens: 2048,
  has_api_key: true,
}

const MOCK_LLM_PROVIDERS: LLMProvidersOut = {
  available: ['openai', 'anthropic', 'ollama', 'azure'],
  active: 'openai',
}

// Route matcher for mock API
export function mockApi<T>(path: string, opts?: { method?: string; json?: unknown }): T {
  const method = opts?.method || 'GET'

  // Auth routes
  if (path === '/auth/me') return SUPERUSER as T
  if (path === '/auth/login') return MOCK_TOKENS as T
  if (path === '/auth/register') return MOCK_TOKENS as T
  if (path === '/auth/refresh') return MOCK_TOKENS as T

  // Usage
  if (path === '/usage') return MOCK_USAGE as T

  // Jobs
  if (path.match(/^\/jobs\?/) || path === '/jobs') return MOCK_JOB_LIST as T
  if (path.match(/^\/jobs\/[\w-]+$/)) {
    const id = path.split('/').pop()
    const job = MOCK_JOBS.find(j => j.id === id) || MOCK_JOBS[0]
    return job as T
  }
  if (path === '/jobs' && method === 'POST') return MOCK_JOBS[2] as T

  // Search
  if (path.startsWith('/search')) return MOCK_SEARCH_HITS as T

  // Chat / Conversations
  if (path === '/conversations' || path.match(/^\/conversations\?/)) return MOCK_CONVERSATIONS as T
  if (path.match(/^\/conversations\/[\w-]+\/messages/)) return MOCK_MESSAGES as T
  if (path.match(/^\/conversations\/[\w-]+$/)) return MOCK_CONVERSATIONS[0] as T
  if (path === '/chat' && method === 'POST') {
    return { id: 'msg-new', role: 'assistant', content: 'This is a mock AI response. The backend is not connected.', created_at: new Date().toISOString() } as T
  }

  // API Keys
  if (path === '/keys' || path.match(/^\/keys\?/)) return MOCK_API_KEYS as T
  if (path === '/keys' && method === 'POST') return { ...MOCK_API_KEYS[0], key: 'ti_new_full_key_shown_once' } as T
  if (path.match(/^\/keys\/[\w-]+$/) && method === 'DELETE') return undefined as T

  // LLM Settings
  if (path === '/llm/config') return MOCK_LLM_CONFIG as T
  if (path === '/llm/providers') return MOCK_LLM_PROVIDERS as T
  if (path === '/llm/config' && method === 'PUT') return MOCK_LLM_CONFIG as T

  // Default fallback
  console.warn(`[MOCK] Unhandled route: ${method} ${path}`)
  return {} as T
}
