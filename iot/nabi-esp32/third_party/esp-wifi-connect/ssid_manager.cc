#include "ssid_manager.h"

#include <esp_log.h>
#include <nvs_flash.h>
#include <algorithm>

#define TAG "SsidManager"
#define NVS_NAMESPACE "wifi"
#define MAX_WIFI_SSID_COUNT 10

static std::string MakeWifiKey(const char* prefix, int index) {
    if (index <= 0) {
        return prefix;
    }
    return std::string(prefix) + std::to_string(index);
}

SsidManager::SsidManager() { LoadFromNvs(); }

SsidManager::~SsidManager() {}

void SsidManager::Clear() {
    ssid_list_.clear();
    const auto result = SaveToNvs();
    if (result != ESP_OK) {
        ESP_LOGE(TAG, "Could not clear saved Wi-Fi credentials: %s", esp_err_to_name(result));
    }
}

void SsidManager::LoadFromNvs() {
    ssid_list_.clear();

    // Load ssid / password / channel from NVS namespace "wifi"
    // ssid, ssid1, ... ssid9
    // password, password1, ... password9
    // channel, channel1, ... channel9 (uint8, optional; missing means unknown)
    nvs_handle_t nvs_handle;
    auto ret = nvs_open(NVS_NAMESPACE, NVS_READONLY, &nvs_handle);
    if (ret != ESP_OK) {
        // The namespace doesn't exist, just return
        ESP_LOGW(TAG, "NVS namespace %s doesn't exist", NVS_NAMESPACE);
        return;
    }
    for (int i = 0; i < MAX_WIFI_SSID_COUNT; i++) {
        auto ssid_key = MakeWifiKey("ssid", i);
        auto password_key = MakeWifiKey("password", i);
        auto channel_key = MakeWifiKey("channel", i);

        char ssid[33];
        char password[65];
        size_t length = sizeof(ssid);
        if (nvs_get_str(nvs_handle, ssid_key.c_str(), ssid, &length) != ESP_OK) {
            continue;
        }
        length = sizeof(password);
        if (nvs_get_str(nvs_handle, password_key.c_str(), password, &length) != ESP_OK) {
            continue;
        }
        uint8_t channel = 0;
        nvs_get_u8(nvs_handle, channel_key.c_str(), &channel);
        ssid_list_.push_back({ssid, password, channel});
    }
    nvs_close(nvs_handle);
}

esp_err_t SsidManager::SaveToNvs() {
    nvs_handle_t nvs_handle;
    auto result = nvs_open(NVS_NAMESPACE, NVS_READWRITE, &nvs_handle);
    if (result != ESP_OK) {
        return result;
    }
    for (int i = 0; i < MAX_WIFI_SSID_COUNT; i++) {
        auto ssid_key = MakeWifiKey("ssid", i);
        auto password_key = MakeWifiKey("password", i);
        auto channel_key = MakeWifiKey("channel", i);

        if (i < ssid_list_.size()) {
            result = nvs_set_str(nvs_handle, ssid_key.c_str(), ssid_list_[i].ssid.c_str());
            if (result == ESP_OK) {
                result =
                    nvs_set_str(nvs_handle, password_key.c_str(), ssid_list_[i].password.c_str());
            }
            if (result == ESP_OK) {
                result = nvs_set_u8(nvs_handle, channel_key.c_str(), ssid_list_[i].channel);
            }
        } else {
            result = nvs_erase_key(nvs_handle, ssid_key.c_str());
            if (result == ESP_ERR_NVS_NOT_FOUND)
                result = ESP_OK;
            if (result == ESP_OK) {
                result = nvs_erase_key(nvs_handle, password_key.c_str());
                if (result == ESP_ERR_NVS_NOT_FOUND)
                    result = ESP_OK;
            }
            if (result == ESP_OK) {
                result = nvs_erase_key(nvs_handle, channel_key.c_str());
                if (result == ESP_ERR_NVS_NOT_FOUND)
                    result = ESP_OK;
            }
        }
        if (result != ESP_OK) {
            nvs_close(nvs_handle);
            return result;
        }
    }
    result = nvs_commit(nvs_handle);
    nvs_close(nvs_handle);
    return result;
}

esp_err_t SsidManager::ReplaceWithSingleSsid(const std::string& ssid, const std::string& password) {
    const auto previous = ssid_list_;
    ssid_list_.clear();
    ssid_list_.push_back({ssid, password, 0});
    auto result = SaveToNvs();
    if (result == ESP_OK) {
        nvs_handle_t nvs_handle;
        result = nvs_open(NVS_NAMESPACE, NVS_READONLY, &nvs_handle);
        if (result == ESP_OK) {
            char saved_ssid[33] = {};
            char saved_password[65] = {};
            size_t ssid_length = sizeof(saved_ssid);
            size_t password_length = sizeof(saved_password);
            result = nvs_get_str(nvs_handle, "ssid", saved_ssid, &ssid_length);
            if (result == ESP_OK) {
                result = nvs_get_str(nvs_handle, "password", saved_password, &password_length);
            }
            if (result == ESP_OK && (ssid != saved_ssid || password != saved_password)) {
                result = ESP_ERR_INVALID_STATE;
            }
            nvs_close(nvs_handle);
        }
    }
    if (result != ESP_OK) {
        ssid_list_ = previous;
        const auto rollback_result = SaveToNvs();
        if (rollback_result != ESP_OK) {
            ESP_LOGE(TAG, "Could not restore saved Wi-Fi settings: %s",
                     esp_err_to_name(rollback_result));
        }
        ESP_LOGE(TAG, "Could not persist and verify Wi-Fi credentials: %s",
                 esp_err_to_name(result));
    }
    return result;
}

void SsidManager::AddSsid(const std::string& ssid, const std::string& password, uint8_t channel) {
    for (auto& item : ssid_list_) {
        if (item.ssid == ssid) {
            ESP_LOGI(TAG, "Updating saved Wi-Fi network");
            item.password = password;
            if (channel != 0) {
                item.channel = channel;
            }
            const auto result = SaveToNvs();
            if (result != ESP_OK) {
                ESP_LOGE(TAG, "Could not update saved Wi-Fi credentials: %s",
                         esp_err_to_name(result));
            }
            return;
        }
    }

    if (ssid_list_.size() >= MAX_WIFI_SSID_COUNT) {
        ESP_LOGW(TAG, "SSID list is full, pop one");
        ssid_list_.pop_back();
    }
    // Add the new ssid to the front of the list
    ssid_list_.insert(ssid_list_.begin(), {ssid, password, channel});
    const auto result = SaveToNvs();
    if (result != ESP_OK) {
        ESP_LOGE(TAG, "Could not save Wi-Fi credentials: %s", esp_err_to_name(result));
    }
}

void SsidManager::UpdateSsidChannel(const std::string& ssid, uint8_t channel) {
    if (channel == 0) {
        return;
    }
    for (auto& item : ssid_list_) {
        if (item.ssid != ssid) {
            continue;
        }
        if (item.channel != channel) {
            ESP_LOGI(TAG, "Updated saved Wi-Fi channel: %u -> %u", item.channel, channel);
            item.channel = channel;
            const auto result = SaveToNvs();
            if (result != ESP_OK) {
                ESP_LOGE(TAG, "Could not update saved Wi-Fi channel: %s", esp_err_to_name(result));
            }
        }
        return;
    }
}

void SsidManager::RemoveSsid(int index) {
    if (index < 0 || index >= ssid_list_.size()) {
        ESP_LOGW(TAG, "Invalid index %d", index);
        return;
    }
    ssid_list_.erase(ssid_list_.begin() + index);
    const auto result = SaveToNvs();
    if (result != ESP_OK) {
        ESP_LOGE(TAG, "Could not remove saved Wi-Fi credentials: %s", esp_err_to_name(result));
    }
}

void SsidManager::SetDefaultSsid(int index) {
    if (index < 0 || index >= ssid_list_.size()) {
        ESP_LOGW(TAG, "Invalid index %d", index);
        return;
    }
    // Move the ssid at index to the front of the list
    auto item = ssid_list_[index];
    ssid_list_.erase(ssid_list_.begin() + index);
    ssid_list_.insert(ssid_list_.begin(), item);
    const auto result = SaveToNvs();
    if (result != ESP_OK) {
        ESP_LOGE(TAG, "Could not select saved Wi-Fi network: %s", esp_err_to_name(result));
    }
}

std::vector<uint8_t> SsidManager::GetSavedChannels() const {
    std::vector<uint8_t> channels;
    for (const auto& item : ssid_list_) {
        if (item.channel == 0) {
            continue;
        }
        if (std::find(channels.begin(), channels.end(), item.channel) == channels.end()) {
            channels.push_back(item.channel);
        }
    }
    return channels;
}
