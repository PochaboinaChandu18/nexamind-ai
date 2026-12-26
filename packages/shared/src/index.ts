/**
 * @nexamind/shared — Shared TypeScript types and Zod schemas
 * Single source of truth for API contracts between frontend and backend
 */

import { z } from 'zod';

// ============================================================================
// Base Schemas
// ============================================================================

/** Standard API response envelope */
export const ApiResponseSchema = <T extends z.ZodTypeAny>(dataSchema: T) =>
  z.object({
    success: z.boolean(),
    data: dataSchema.optional(),
    error: z
      .object({
        code: z.string(),
        message: z.string(),
        details: z.record(z.unknown()).optional(),
      })
      .optional(),
    meta: z
      .object({
        timestamp: z.string().datetime(),
        requestId: z.string().optional(),
      })
      .optional(),
  });

/** Pagination parameters */
export const PaginationParamsSchema = z.object({
  page: z.coerce.number().int().positive().default(1),
  limit: z.coerce.number().int().positive().max(100).default(20),
});

/** Pagination metadata */
export const PaginationMetaSchema = z.object({
  page: z.number().int().positive(),
  limit: z.number().int().positive(),
  total: z.number().int().nonnegative(),
  totalPages: z.number().int().nonnegative(),
});

// ============================================================================
// Auth Schemas
// ============================================================================

// Helper function to validate UTF-8 byte length safely in browser and node environments
// Uses Node.js Buffer for consistency across environments
const getUtf8ByteLength = (str: string): number => {
  // Node.js Buffer works for UTF-8 encoding
  // @ts-expect-error - Buffer is available in both Node.js and modern browsers via globalThis
  const Buffer = globalThis.Buffer;
  if (Buffer && typeof Buffer.from === 'function') {
    return Buffer.from(str, 'utf-8').byteLength;
  }
  // Fallback: estimate (ASCII safe, most common case)
  return str.length;
};

/** User registration request */
export const RegisterRequestSchema = z.object({
  email: z.string().email(),
  password: z
    .string()
    .min(8)
    .refine(val => getUtf8ByteLength(val) <= 72, {
      message: 'Password must not exceed 72 bytes in UTF-8 encoding',
    }),
  name: z.string().min(1).max(100).optional(),
});

/** User login request */
export const LoginRequestSchema = z.object({
  email: z.string().email(),
  password: z
    .string()
    .min(1)
    .refine(val => getUtf8ByteLength(val) <= 72, {
      message: 'Password must not exceed 72 bytes in UTF-8 encoding',
    }),
});

/** Token response - access token only (refresh token in HttpOnly cookie) */
export const TokenResponseSchema = z.object({
  access_token: z.string(),
  token_type: z.literal('Bearer'),
  expires_in: z.number().int().positive(),
});

/** Access token response type */
export type AccessTokenResponse = z.infer<typeof TokenResponseSchema>;

/** Refresh token cookie name (server-controlled via HttpOnly cookie) */
export const REFRESH_TOKEN_COOKIE_NAME = 'refresh_token';

/** User profile (public) */
export const UserProfileSchema = z.object({
  id: z.string().uuid(),
  email: z.string().email(),
  name: z.string().nullable(),
  created_at: z.string().datetime(),
  updated_at: z.string().datetime(),
});

// ============================================================================
// Chat Schemas
// ============================================================================

/** Message role */
export const MessageRoleSchema = z.enum(['user', 'assistant', 'system']);

/** Chat message */
export const ChatMessageSchema = z.object({
  id: z.string().uuid(),
  role: MessageRoleSchema,
  content: z.string(),
  createdAt: z.string().datetime(),
  metadata: z.record(z.unknown()).optional(),
});

/** Chat session */
export const ChatSessionSchema = z.object({
  id: z.string().uuid(),
  title: z.string().max(200),
  createdAt: z.string().datetime(),
  updatedAt: z.string().datetime(),
  messageCount: z.number().int().nonnegative(),
});

/** Create chat session request */
export const CreateChatSessionRequestSchema = z.object({
  title: z.string().min(1).max(200).optional(),
});

/** Send message request */
export const SendMessageRequestSchema = z.object({
  content: z.string().min(1).max(32000),
  sessionId: z.string().uuid().optional(),
});

// ============================================================================
// Document Schemas
// ============================================================================

/** Supported document types */
export const DocumentTypeSchema = z.enum(['pdf', 'docx', 'txt']);

/** Document metadata */
export const DocumentSchema = z.object({
  id: z.string().uuid(),
  filename: z.string().max(255),
  type: DocumentTypeSchema,
  size: z.number().int().positive(),
  mimeType: z.string(),
  status: z.enum(['uploading', 'processing', 'ready', 'error']),
  createdAt: z.string().datetime(),
  updatedAt: z.string().datetime(),
  error: z.string().optional(),
});

/** Document upload response */
export const DocumentUploadResponseSchema = z.object({
  document: DocumentSchema,
  uploadUrl: z.string().url().optional(), // For direct-to-R2 uploads
});

/** Document query request */
export const DocumentQueryRequestSchema = z.object({
  question: z.string().min(1).max(2000),
  documentIds: z.array(z.string().uuid()).min(1).max(10),
  topK: z.coerce.number().int().positive().max(20).default(5),
});

/** Document query response */
export const DocumentQueryResponseSchema = z.object({
  answer: z.string(),
  sources: z.array(
    z.object({
      documentId: z.string().uuid(),
      filename: z.string(),
      excerpt: z.string(),
      score: z.number(),
    })
  ),
});

// ============================================================================
// Health / System Schemas
// ============================================================================

/** Health check response */
export const HealthResponseSchema = z.object({
  status: z.enum(['ok', 'degraded', 'down']),
  version: z.string(),
  timestamp: z.string().datetime(),
  services: z
    .record(
      z.object({
        status: z.enum(['ok', 'degraded', 'down']),
        latencyMs: z.number().optional(),
      })
    )
    .optional(),
});

// ============================================================================
// Type Exports (inferred from schemas)
// ============================================================================

export type ApiResponse<T = unknown> = {
  success: boolean;
  data?: T;
  error?: { code: string; message: string; details?: Record<string, unknown> };
  meta?: { timestamp: string; requestId?: string };
};
export type PaginationParams = z.infer<typeof PaginationParamsSchema>;
export type PaginationMeta = z.infer<typeof PaginationMetaSchema>;

export type RegisterRequest = z.infer<typeof RegisterRequestSchema>;
export type LoginRequest = z.infer<typeof LoginRequestSchema>;
export type TokenResponse = z.infer<typeof TokenResponseSchema>;
export type UserProfile = z.infer<typeof UserProfileSchema>;

export type MessageRole = z.infer<typeof MessageRoleSchema>;
export type ChatMessage = z.infer<typeof ChatMessageSchema>;
export type ChatSession = z.infer<typeof ChatSessionSchema>;
export type CreateChatSessionRequest = z.infer<typeof CreateChatSessionRequestSchema>;
export type SendMessageRequest = z.infer<typeof SendMessageRequestSchema>;

export type DocumentType = z.infer<typeof DocumentTypeSchema>;
export type Document = z.infer<typeof DocumentSchema>;
export type DocumentUploadResponse = z.infer<typeof DocumentUploadResponseSchema>;
export type DocumentQueryRequest = z.infer<typeof DocumentQueryRequestSchema>;
export type DocumentQueryResponse = z.infer<typeof DocumentQueryResponseSchema>;

export type HealthResponse = z.infer<typeof HealthResponseSchema>;
