# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: See the NOTICE file distributed with this work for additional information regarding copyright ownership
# SPDX-FileContributor: Licensed to the Apache Software Foundation (ASF) under one or more contributor license agreements

import logging
import shlex

from minifi_behave.containers.container_linux import LinuxContainer
from minifi_behave.core.helpers import wait_for_condition
from minifi_behave.core.minifi_test_context import MinifiTestContext

logger = logging.getLogger(__name__)


class SeaweedfsS3ServerContainer(LinuxContainer):
    """S3 server which, unlike s3mock, rejects requests signed with unknown access keys"""

    IMAGE = "chrislusf/seaweedfs:3.80"
    PORT = 8333
    BUCKET = "test_bucket"

    def __init__(self, test_context: MinifiTestContext):
        super().__init__(
            SeaweedfsS3ServerContainer.IMAGE,
            f"seaweedfs-s3-server-{test_context.scenario_id}",
            test_context.network,
            command="server -s3 -dir=/data",
        )

    def deploy(self, context: MinifiTestContext | None) -> bool:
        super().deploy(context)
        started = wait_for_condition(
            condition=lambda: "Start Seaweed S3 API Server" in self.get_logs(),
            timeout_seconds=60,
            bail_condition=lambda: self.exited,
            context=context,
        )
        # s3.bucket.create rejects underscores, but path-style addressing needs a bucket name which is not DNS compatible
        return started and self._weed_shell(f"fs.mkdir /buckets/{SeaweedfsS3ServerContainer.BUCKET}")

    def add_user(self, user: str, access_key: str, secret_key: str) -> bool:
        return self._weed_shell(
            f"s3.configure -user={user} -access_key={access_key} -secret_key={secret_key} -actions=Read,List,Write,Admin -apply"
        )

    def delete_user(self, user: str) -> bool:
        return self._weed_shell(f"s3.configure -user={user} -delete -apply")

    def put_object(self, key: str, content: str) -> bool:
        local_path = f"/tmp/{key}"
        command = (
            f"printf %s {shlex.quote(content)} > {shlex.quote(local_path)} && "
            f"weed filer.copy {shlex.quote(local_path)} http://localhost:8888/buckets/{SeaweedfsS3ServerContainer.BUCKET}/"
        )
        code, output = self.exec_run(["sh", "-c", command])
        logger.info(f"Uploading '{key}' to seaweedfs returned {code}: {output}")
        return code == 0

    def _weed_shell(self, command: str) -> bool:
        code, output = self.exec_run(["sh", "-c", f"echo {shlex.quote(command)} | weed shell"])
        logger.info(f"weed shell '{command}' returned {code}: {output}")
        return code == 0
