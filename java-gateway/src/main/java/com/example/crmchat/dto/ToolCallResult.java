package com.example.crmchat.dto;

import java.util.Map;

public record ToolCallResult(String name, Map<String, Object> args, String result) {
}
