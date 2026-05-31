package com.example.crmchat;

import com.example.crmchat.client.AiServiceClient;
import com.example.crmchat.controller.ChatController;
import com.example.crmchat.dto.ChatRequest;
import com.example.crmchat.dto.ChatResponse;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

import java.util.List;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@TestPropertySource(properties = "ai.base-url=http://localhost:0")
class ChatControllerTest {

    @Autowired
    WebTestClient webTestClient;

    @MockBean
    AiServiceClient aiServiceClient;

    @Test
    void postChat_returnsAiResponse() {
        ChatResponse stub = new ChatResponse("FAQ", "答案", List.of(), List.of());
        when(aiServiceClient.chat(any(ChatRequest.class))).thenReturn(Mono.just(stub));

        webTestClient.post().uri("/api/chat")
                .bodyValue(new ChatRequest("s1", "积分怎么查"))
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.route").isEqualTo("FAQ")
                .jsonPath("$.answer").isEqualTo("答案");
    }

    @Test
    void postChat_onError_returnsFallback() {
        when(aiServiceClient.chat(any(ChatRequest.class)))
                .thenReturn(Mono.error(new RuntimeException("boom")));

        webTestClient.post().uri("/api/chat")
                .bodyValue(new ChatRequest("s1", "x"))
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.route").isEqualTo("unknown")
                .jsonPath("$.answer").value(s -> {
                    if (!String.valueOf(s).contains("智能服务暂不可用")) {
                        throw new AssertionError("expected fallback text");
                    }
                });
    }
}
