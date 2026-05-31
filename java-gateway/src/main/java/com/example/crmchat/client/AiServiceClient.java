package com.example.crmchat.client;

import com.example.crmchat.dto.ChatRequest;
import com.example.crmchat.dto.ChatResponse;
import reactor.core.publisher.Mono;

/**
 * 调用 Python AI 子服务的抽象接口。
 * <p>定义为接口便于测试时 mock，符合解耦原则。
 */
public interface AiServiceClient {
    Mono<ChatResponse> chat(ChatRequest request);
}
