package com.example.crmchat.dto;

/**
 * 用户面入参（与 Python /ai/chat 请求体一一对应）。
 */
public record ChatRequest(String session_id, String question) {
}
