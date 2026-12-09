// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: See the NOTICE file distributed with this work for additional information regarding copyright ownership
// SPDX-FileContributor: Licensed to the Apache Software Foundation (ASF) under one or more contributor license agreements

#include "utils/MinifiStateFile.h"

#include <fstream>
#include <utility>

#include "core/logging/LoggerFactory.h"
#include "rapidjson/document.h"
#include "rapidjson/prettywriter.h"
#include "rapidjson/stringbuffer.h"
#include "utils/file/FileUtils.h"
#include "minifi-cpp/utils/gsl.h"

namespace org::apache::nifi::minifi::utils {

namespace {
rapidjson::Document readDocument(const std::filesystem::path& path, core::logging::Logger& logger) {
  rapidjson::Document doc;
  doc.SetObject();
  if (!std::filesystem::exists(path)) {
    return doc;
  }

  const std::string content = file::get_content(path);
  rapidjson::Document parsed;
  if (const rapidjson::ParseResult res = parsed.Parse(content.c_str(), content.size()); !res || !parsed.IsObject()) {
    logger.log_warn("MiNiFi state file '{}' is not a valid JSON object, ignoring its content", path);
    return doc;
  }
  return parsed;
}

void writeDocument(const std::filesystem::path& path, const rapidjson::Document& doc, core::logging::Logger& logger) {
  rapidjson::StringBuffer buffer;
  rapidjson::PrettyWriter<rapidjson::StringBuffer> writer(buffer);
  doc.Accept(writer);

  if (path.has_parent_path() && file::create_dir(path.parent_path()) != 0) {
    logger.log_error("Failed to create directory for MiNiFi state file '{}'", path);
    return;
  }

  auto tmp_path = path;
  tmp_path += ".tmp";
  {
    std::ofstream tmp_file{tmp_path, std::ios::binary | std::ios::trunc};
    tmp_file.write(buffer.GetString(), gsl::narrow<std::streamsize>(buffer.GetSize()));
    if (!tmp_file) {
      logger.log_error("Failed to write MiNiFi state file '{}'", tmp_path);
      return;
    }
  }

  std::error_code ec;
  std::filesystem::rename(tmp_path, path, ec);
  if (ec) {
    logger.log_error("Failed to move '{}' to '{}': {}", tmp_path, path, ec.message());
  }
}
}  // namespace

MinifiStateFile::MinifiStateFile(std::filesystem::path path)
    : path_(std::move(path)),
      logger_(core::logging::LoggerFactory<MinifiStateFile>::getLogger()) {}

std::optional<std::string> MinifiStateFile::get(std::string_view key) const {
  std::lock_guard lock(mutex_);
  const auto doc = readDocument(path_, *logger_);
  const auto it = doc.FindMember(rapidjson::StringRef(key.data(), key.size()));
  if (it == doc.MemberEnd() || !it->value.IsString()) {
    return std::nullopt;
  }
  return std::string{it->value.GetString(), it->value.GetStringLength()};
}

void MinifiStateFile::set(std::string_view key, std::string_view value) {
  std::lock_guard lock(mutex_);
  auto doc = readDocument(path_, *logger_);
  auto& allocator = doc.GetAllocator();
  rapidjson::Value json_value(value.data(), gsl::narrow<rapidjson::SizeType>(value.size()), allocator);
  if (const auto it = doc.FindMember(rapidjson::StringRef(key.data(), key.size())); it != doc.MemberEnd()) {
    it->value = std::move(json_value);
  } else {
    doc.AddMember(rapidjson::Value(key.data(), gsl::narrow<rapidjson::SizeType>(key.size()), allocator), std::move(json_value), allocator);
  }
  writeDocument(path_, doc, *logger_);
}

void MinifiStateFile::remove(std::string_view key) {
  std::lock_guard lock(mutex_);
  auto doc = readDocument(path_, *logger_);
  if (doc.RemoveMember(rapidjson::StringRef(key.data(), key.size()))) {
    writeDocument(path_, doc, *logger_);
  }
}

}  // namespace org::apache::nifi::minifi::utils
