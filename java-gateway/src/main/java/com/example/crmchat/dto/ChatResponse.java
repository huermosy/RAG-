package com.example.crmchat.dto;

import com.fasterxml.jackson.annotation.JsonProperty;

import java.util.List;

/**
 * Python AI 子服务返回结构 —— Java 透传给前端。
 */
public record ChatResponse(
        String route,
        String answer,
        @JsonProperty("evidence") List<Evidence> evidence,
        @JsonProperty("tool_calls") List<ToolCallResult> toolCalls
) {
}
