// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: See the NOTICE file distributed with this work for additional information regarding copyright ownership
// SPDX-FileContributor: Licensed to the Apache Software Foundation (ASF) under one or more contributor license agreements

#pragma once

#include <filesystem>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <string_view>

#include "minifi-cpp/core/logging/Logger.h"

namespace org::apache::nifi::minifi::utils {

class MinifiStateFile {
 public:
  static constexpr std::string_view DefaultFileName = "minifi_state.json";

  explicit MinifiStateFile(std::filesystem::path path);

  [[nodiscard]] std::optional<std::string> get(std::string_view key) const;
  void set(std::string_view key, std::string_view value);
  void remove(std::string_view key);

  [[nodiscard]] const std::filesystem::path& getPath() const { return path_; }

 private:
  std::filesystem::path path_;
  mutable std::mutex mutex_;
  std::shared_ptr<core::logging::Logger> logger_;
};

}  // namespace org::apache::nifi::minifi::utils
