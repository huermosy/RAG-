package com.example.crmchat.controller;

import com.example.crmchat.client.AiServiceClient;
import com.example.crmchat.dto.ChatRequest;
import com.example.crmchat.dto.ChatResponse;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.util.Map;

/**
 * 对外 REST 入口。
 * <ul>
 *   <li>POST /api/chat —— 同步 JSON 返回</li>
 *   <li>GET  /api/chat/stream —— SSE 流式（【D】POC 实现，与视频中"WebClient 未来流式扩展"对齐）</li>
 * </ul>
 */
@RestController
@RequestMapping("/api/chat")
public class ChatController {

    private final AiServiceClient aiServiceClient;

    public ChatController(AiServiceClient aiServiceClient) {
        this.aiServiceClient = aiServiceClient;
    }

    @PostMapping
    public Mono<ChatResponse> chat(@RequestBody ChatRequest request) {
        return aiServiceClient.chat(request)
                .onErrorResume(this::fallback);
    }

    /**
     * 极简 SSE：将一次 Python 调用的最终回答按字符切片发出，模拟"流式输出"。
     * 这样无需 Python 侧改造也能演示 WebFlux 的流式能力。
     */
    @GetMapping(value = "/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> stream(@RequestParam(defaultValue = "default") String session_id,
                               @RequestParam String question) {
        ChatRequest req = new ChatRequest(session_id, question);
        return aiServiceClient.chat(req)
                .onErrorResume(this::fallback)
                .flatMapMany(resp -> {
                    String prefix = "[route=" + resp.route() + "]\n";
                    String body = (resp.answer() == null ? "" : resp.answer());
                    String full = prefix + body;
                    // 按字符切片，30ms 间隔，模拟流式
                    return Flux.fromIterable(java.util.stream.IntStream
                                    .range(0, full.length())
                                    .mapToObj(i -> String.valueOf(full.charAt(i)))
                                    .toList())
                            .delayElements(Duration.ofMillis(30));
                });
    }

    private Mono<ChatResponse> fallback(Throwable e) {
        return Mono.just(new ChatResponse(
                "unknown",
                "智能服务暂不可用，请稍后再试：" + e.getMessage(),
                java.util.List.of(),
                java.util.List.of()
        ));
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }
}
