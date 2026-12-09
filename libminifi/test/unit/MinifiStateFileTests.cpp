// SPDX-License-Identifier: Apache-2.0
// SPDX-FileCopyrightText: See the NOTICE file distributed with this work for additional information regarding copyright ownership
// SPDX-FileContributor: Licensed to the Apache Software Foundation (ASF) under one or more contributor license agreements
#include <fstream>
#include <string>

#include "catch2/generators/catch_generators.hpp"
#include "unit/Catch.h"
#include "unit/TestBase.h"
#include "utils/MinifiStateFile.h"
#include "utils/file/FileUtils.h"

namespace org::apache::nifi::minifi::test {

TEST_CASE("MinifiStateFile returns nothing when the file does not exist", "[minifistatefile]") {
  TestController test_controller;
  const auto path = test_controller.createTempDirectory() / "minifi_state.json";
  const utils::MinifiStateFile state_file{path};

  CHECK_FALSE(state_file.get("key"));
  CHECK_FALSE(std::filesystem::exists(path));
}

TEST_CASE("MinifiStateFile can set, get and remove entries", "[minifistatefile]") {
  TestController test_controller;
  const auto path = test_controller.createTempDirectory() / "minifi_state.json";
  utils::MinifiStateFile state_file{path};

  state_file.set("key", "value");
  CHECK(state_file.get("key") == "value");

  state_file.set("key", "other value");
  CHECK(state_file.get("key") == "other value");
  CHECK(utils::MinifiStateFile{path}.get("key") == "other value");

  state_file.remove("key");
  CHECK_FALSE(state_file.get("key"));
  CHECK_FALSE(utils::MinifiStateFile{path}.get("key"));
}

TEST_CASE("MinifiStateFile keeps unrelated entries", "[minifistatefile]") {
  TestController test_controller;
  const auto path = test_controller.createTempDirectory() / "minifi_state.json";
  std::ofstream{path} << R"({"unrelated": "keep me", "nested": {"a": 1}})";
  utils::MinifiStateFile state_file{path};

  state_file.set("key", "value");
  state_file.remove("key");

  CHECK(state_file.get("unrelated") == "keep me");
  CHECK(utils::file::get_content(path).find(R"("a": 1)") != std::string::npos);
}

TEST_CASE("MinifiStateFile ignores invalid content", "[minifistatefile]") {
  TestController test_controller;
  const auto path = test_controller.createTempDirectory() / "minifi_state.json";
  std::ofstream{path} << GENERATE("not a json", R"(["an", "array"])");
  utils::MinifiStateFile state_file{path};

  CHECK_FALSE(state_file.get("key"));
  state_file.set("key", "value");
  CHECK(state_file.get("key") == "value");
}

TEST_CASE("MinifiStateFile ignores non-string values", "[minifistatefile]") {
  TestController test_controller;
  const auto path = test_controller.createTempDirectory() / "minifi_state.json";
  std::ofstream{path} << R"({"key": 42})";
  const utils::MinifiStateFile state_file{path};

  CHECK_FALSE(state_file.get("key"));
}

}  // namespace org::apache::nifi::minifi::test
