# SPDX-License-Identifier: Apache-2.0
# SPDX-FileCopyrightText: See the NOTICE file distributed with this work for additional information regarding copyright ownership
# SPDX-FileContributor: Licensed to the Apache Software Foundation (ASF) under one or more contributor license agreements

import hashlib
import random
import string

import humanfriendly
from behave import step, then
from containers.kinesis_server_container import KinesisServerContainer
from containers.s3_server_container import S3ServerContainer
from containers.seaweedfs_s3_server_container import SeaweedfsS3ServerContainer
from minifi_behave.containers.directory import Directory
from minifi_behave.containers.file import File
from minifi_behave.core.helpers import log_due_to_failure, wait_for_condition
from minifi_behave.core.minifi_test_context import MinifiTestContext
from minifi_behave.minifi.processor import Processor
from minifi_behave.steps import (
    checking_steps,  # noqa: F401
    configuration_steps,  # noqa: F401
    core_steps,  # noqa: F401
    flow_building_steps,  # noqa: F401
)


@step("a {processor_name} processor set up to communicate with an s3 server")
@step("a {processor_name} processor set up to communicate with the same s3 server")
def setup_s3_processor(context: MinifiTestContext, processor_name: str):
    processor = Processor(processor_name, processor_name)
    processor.add_property("Object Key", "test_object_key")
    processor.add_property("Bucket", "test_bucket")
    processor.add_property("Access Key", "test_access_key")
    processor.add_property("Secret Key", "test_secret")
    processor.add_property("Endpoint Override URL", f"http://s3-server-{context.scenario_id}:9090")
    processor.add_property("Proxy Host", "")
    processor.add_property("Proxy Port", "")
    processor.add_property("Proxy Username", "")
    processor.add_property("Proxy Password", "")

    context.get_or_create_default_minifi_container().flow_definition.add_processor(processor)


@step("the s3 server starts up")
def start_s3_server(context: MinifiTestContext):
    context.containers["s3-server"] = S3ServerContainer(context)
    assert context.containers["s3-server"].deploy(context)


@step('the object on the s3 server is "{object_data}"')
def verify_s3_object_data(context: MinifiTestContext, object_data: str):
    s3_server_container = context.containers["s3-server"]
    assert isinstance(s3_server_container, S3ServerContainer)
    assert s3_server_container.check_s3_server_object_data(object_data)


@step('the object content type on the s3 server is "{content_type}" and the object metadata matches use metadata')
def verify_s3_object_content_type_and_metadata(context: MinifiTestContext, content_type: str):
    s3_server_container = context.containers["s3-server"]
    assert isinstance(s3_server_container, S3ServerContainer)
    assert s3_server_container.check_s3_server_object_metadata(content_type)


@step("the object bucket on the s3 server is empty in less than 10 seconds")
def verify_s3_bucket_empty(context):
    s3_server_container = context.containers["s3-server"]
    assert isinstance(s3_server_container, S3ServerContainer)
    assert wait_for_condition(
        condition=lambda: s3_server_container.is_s3_bucket_empty(),
        timeout_seconds=10,
        bail_condition=lambda: s3_server_container.exited,
        context=context,
    )


@step("the object on the s3 server is present and matches the original hash")
def verify_s3_object_hash_matches(context):
    s3_server_container = context.containers["s3-server"]

    assert isinstance(s3_server_container, S3ServerContainer)
    assert s3_server_container.check_s3_server_object_hash(context.original_hash)


def computeMD5hash(my_string):
    m = hashlib.md5()
    m.update(my_string.encode("utf-8"))
    return m.hexdigest()


@step('there is a 6MB file at the "/tmp/input" directory and we keep track of the hash of that')
def create_6mb_file_and_track_hash(context):
    size = humanfriendly.parse_size("6MB")
    content = "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(size))
    new_dir = Directory("/tmp/input")
    new_dir.files["input.txt"] = content
    context.get_or_create_default_minifi_container().dirs.append(new_dir)
    context.original_hash = computeMD5hash(content)


@step("a kinesis server is set up in correspondence with the PutKinesisStream")
def setup_kinesis_server(context):
    context.containers["kinesis-server"] = KinesisServerContainer(context)


@then('there is a record on the kinesis server with "{record_data}"')
def verify_kinesis_record_data(context, record_data):
    assert context.containers["kinesis-server"].check_kinesis_server_record_data(record_data) or log_due_to_failure(
        context
    )


TEST_AWS_USERS = {
    "alice": ("AKALICEEXAMPLE", "alice_secret"),
    "bob": ("AKBOBEXAMPLE", "bob_secret"),
}
ROTATED_AWS_KEYS_PATH = "/tmp/rotated_aws_keys"

# Reports an expiration within the SDK's 5 minute refresh window, so it is invoked again for every credential lookup
CREDENTIAL_PROCESS_SCRIPT = f"""#!/bin/sh
if [ -f {ROTATED_AWS_KEYS_PATH} ]; then . {ROTATED_AWS_KEYS_PATH}; fi
EXPIRATION=$(date -u -d "@$(( $(date +%s) + 120 ))" +%Y-%m-%dT%H:%M:%SZ)
printf '{{"Version": 1, "AccessKeyId": "%s", "SecretAccessKey": "%s", "Expiration": "%s"}}' "$TEST_AWS_ACCESS_KEY" "$TEST_AWS_SECRET_KEY" "$EXPIRATION"
"""


@step('the seaweedfs s3 server starts up with the "{user}" user')
def start_seaweedfs_s3_server(context: MinifiTestContext, user: str):
    seaweedfs = SeaweedfsS3ServerContainer(context)
    context.containers["seaweedfs-s3-server"] = seaweedfs
    assert seaweedfs.deploy(context)
    assert seaweedfs.add_user(user, *TEST_AWS_USERS[user])


@step('the object "{key}" with the content "{content}" is uploaded to the seaweedfs s3 server')
def upload_object_to_seaweedfs(context: MinifiTestContext, key: str, content: str):
    assert context.containers["seaweedfs-s3-server"].put_object(key, content)


@step(
    'a {processor_name} processor set up to communicate with the seaweedfs s3 server using the default credential chain of the "{user}" user'
)
def setup_s3_processor_with_default_credential_chain(context: MinifiTestContext, processor_name: str, user: str):
    processor = Processor(processor_name, processor_name)
    processor.add_property("Bucket", SeaweedfsS3ServerContainer.BUCKET)
    processor.add_property("Use Default Credentials", "true")
    processor.add_property(
        "Endpoint Override URL", f"http://seaweedfs-s3-server-{context.scenario_id}:{SeaweedfsS3ServerContainer.PORT}"
    )
    minifi = context.get_or_create_default_minifi_container()
    minifi.flow_definition.add_processor(processor)

    if getattr(context, "default_chain_credentials_user", None) == user:
        return
    context.default_chain_credentials_user = user
    access_key, secret_key = TEST_AWS_USERS[user]
    minifi.files.append(File("/tmp/aws/credential_process.sh", CREDENTIAL_PROCESS_SCRIPT, permissions=0o755))
    minifi.files.append(File("/tmp/aws/config", "[default]\ncredential_process = /tmp/aws/credential_process.sh\n"))
    minifi.environment += [
        "AWS_CONFIG_FILE=/tmp/aws/config",
        "AWS_SHARED_CREDENTIALS_FILE=/tmp/aws/credentials",
        "AWS_EC2_METADATA_DISABLED=true",
        f"TEST_AWS_ACCESS_KEY={access_key}",
        f"TEST_AWS_SECRET_KEY={secret_key}",
    ]


@step('the default chain AWS credentials are rotated from the "{old_user}" user to the "{new_user}" user')
def rotate_default_chain_credentials(context: MinifiTestContext, old_user: str, new_user: str):
    seaweedfs = context.containers["seaweedfs-s3-server"]
    access_key, secret_key = TEST_AWS_USERS[new_user]
    assert seaweedfs.add_user(new_user, access_key, secret_key)
    keys = f"TEST_AWS_ACCESS_KEY={access_key}\nTEST_AWS_SECRET_KEY={secret_key}\n"
    code, output = context.get_or_create_default_minifi_container().exec_run(
        [
            "sh",
            "-c",
            f"printf '{keys}' > {ROTATED_AWS_KEYS_PATH}.tmp && mv {ROTATED_AWS_KEYS_PATH}.tmp {ROTATED_AWS_KEYS_PATH}",
        ]
    )
    assert code == 0, output
    assert seaweedfs.delete_user(old_user)
