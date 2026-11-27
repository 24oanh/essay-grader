package com.example.essayscoring.service;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.springframework.stereotype.Service;

/** Lưu mô hình chấm điểm đang được dùng (admin chọn). Ghi ra file để không mất khi restart. */
@Service
public class ModelSettingsService {

    public static final List<String> AVAILABLE = List.of("roberta-base", "deberta-v3-large");
    public static final String DEFAULT = "roberta-base";

    private static final Path FILE = Path.of("data", "active-model.txt");

    private volatile String active;

    public ModelSettingsService() {
        String loaded = DEFAULT;
        try {
            if (Files.exists(FILE)) {
                String s = Files.readString(FILE, StandardCharsets.UTF_8).trim();
                if (AVAILABLE.contains(s)) loaded = s;
            }
        } catch (IOException ignored) {
            // dùng mặc định
        }
        this.active = loaded;
    }

    public String getActive() {
        return active;
    }

    public synchronized void setActive(String model) {
        if (!AVAILABLE.contains(model)) {
            throw new IllegalArgumentException("Mô hình không hợp lệ: " + model);
        }
        this.active = model;
        try {
            Files.createDirectories(FILE.getParent());
            Files.writeString(FILE, model, StandardCharsets.UTF_8);
        } catch (IOException ignored) {
            // vẫn giữ trong bộ nhớ nếu không ghi được file
        }
    }
}
