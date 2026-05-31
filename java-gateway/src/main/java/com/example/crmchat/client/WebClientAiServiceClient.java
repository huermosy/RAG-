package com.example.crmchat.client;

import com.example.crmchat.dto.ChatRequest;
import com.example.crmchat.dto.ChatResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

import java.time.Duration;

/**
 * 视频明确【V】：Java 侧用 WebClient（非阻塞、响应式）调用 Python /ai/chat。
 */
@Component
public class WebClientAiServiceClient implements AiServiceClient {

    private static final Logger log = LoggerFactory.getLogger(WebClientAiServiceClient.class);

    private final WebClient webClient;
    private final Duration timeout;

    public WebClientAiServiceClient(
            WebClient aiWebClient,
            @Value("${ai.timeout-seconds:60}") long timeoutSeconds
    ) {
        this.webClient = aiWebClient;
        this.timeout = Duration.ofSeconds(timeoutSeconds);
    }

    @Override
    public Mono<ChatResponse> chat(ChatRequest request) {
        return webClient.post()
                .uri("/ai/chat")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(request)
                .retrieve()
                .bodyToMono(ChatResponse.class)
                .timeout(timeout)
                .doOnError(e -> log.error("调用 Python AI 服务失败: {}", e.getMessage()));
    }
}
