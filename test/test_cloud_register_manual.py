# This script will be used by SA team to:
# Test the following functionalities work well together:
# 1. terraform
# 2. cloud register
# 3. cloud functional verification

# Prerequisites:
# 1. (for AWS) Use the AWS credentials that you want to create resources in.
#    (for GCP) It will need your GCP credentials as you run.
# 2. Use the anyscale credentials that you want to register the cloud to.
# 3. Have terraform installed and python package python_terraform installed.
# 4. Run this script in product repo.

from datetime import datetime
import os
import re
import subprocess
import sys
import argparse
import boto3
import time
from rich.progress import track

from python_terraform import IsFlagged, IsNotFlagged, Terraform


class _BestEffortStream:
    """A stdout or stderr whose failures never raise.

    Used after apply: a closed pipe must not stop the cleanup and destroy.
    """

    def __init__(self, stream):
        self._stream = stream

    def write(self, text):
        try:
            self._stream.write(text)
        except (OSError, ValueError):
            self._discard()
        return len(text)

    def flush(self):
        try:
            self._stream.flush()
        except (OSError, ValueError):
            self._discard()

    def _discard(self):
        # Send the rest, and what subprocesses write, to devnull, so that the
        # flush when Python exits can't fail and change the exit code.
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, self._stream.fileno())
            os.close(devnull)
        except (OSError, ValueError):
            pass

    def __getattr__(self, name):
        return getattr(self._stream, name)


def _ignore_output_errors():
    sys.stdout = _BestEffortStream(sys.stdout)
    sys.stderr = _BestEffortStream(sys.stderr)


# Feel free to edit the following variables for AWS
def _get_terraform_anyscale_v2_e2e_public_vars_aws():
    """Get the variables for the aws terraform apply.
    The variables are required by the terraform as input variables.
    """
    return {
        "aws_region": "us-east-2",
        "customer_ingress_cidr_ranges": "0.0.0.0/0",
        "anyscale_access_role_trusted_role_arns": [
            "arn:aws:iam::623395924981:root",  # staging
            "arn:aws:iam::521861002309:root",  # predeploy
            "arn:aws:iam::525325868955:root",  # production
        ],
    }


# Feel free to edit the following variables for GCP
def _get_terraform_anyscale_v2_e2e_public_vars_gcp(
    billing_account_id: str, anyscale_org_id: str, root_folder_number: str
):
    """Get the variables for the gcp anyscale-v2-commonname terraform apply.
    The variables are required by the terraform as input variables.
    """
    return {
        "anyscale_google_region": "us-central1",
        "anyscale_google_zone": "us-central1-a",
        "anyscale_org_id": anyscale_org_id,  # Anyscale org id.
        "customer_ingress_cidr_ranges": "0.0.0.0/0",  # Suggested by the terraform.  # noqa: E501
        "root_folder_number": root_folder_number,  # This is the folder id of the folder "cloud-setup-terraform-test" in gcp.  # noqa: E501
        "billing_account_id": billing_account_id,
    }


def _parse_registration_command(input_string):
    """Parse the registration command from the terraform output."""
    pattern = r"EOT\n(.*?)EOT"
    match = re.search(pattern, input_string, re.DOTALL)
    if not match:
        return None

    registration_command = match.group(1)
    print(registration_command)
    return _parse_options(registration_command)


def _parse_options(input_string):
    """Parse the options from the registration command."""
    matches = re.findall(r"--(\S+?)\s(\S+)", input_string)
    return {key: value.strip() for key, value in matches}


def _add_option(args, option, value):
    """Append an option and its value unless the value is None."""
    if value is not None:
        args.extend([option, value])


# get_cloud_id_and_name in anyscale/cloud_utils.py looks up a cloud by name with
# POST /api/v2/clouds/find_by_name. A missing cloud is that API's 404, which the
# CLI formats as an "API Exception (404) from POST ..." error.
_CLOUD_LOOKUP_NOT_FOUND = "api exception (404) from post /api/v2/clouds/find_by_name"


def _is_cloud_not_found(output, cloud_name):
    """Return True only for get_cloud_id_and_name's missing-cloud error.

    The output must be the 404 from the cloud name lookup. If it names a cloud,
    the name must be the cloud this run created.
    """
    text = output.lower()
    if _CLOUD_LOOKUP_NOT_FOUND not in text or "reason: not found" not in text:
        return False
    named_clouds = re.findall(
        r"cloud\s+(?:with\s+name|named)\s+\\?['\"]([^'\"\\]+)", text
    )
    named_clouds += re.findall(r"cloud\s+\\?['\"]([^'\"\\]+)", text)
    if not named_clouds:
        named_clouds = [
            name.rstrip(".,;")
            for name in re.findall(
                r"cloud\s+(?:with\s+name|named)\s+([^\s,;}]+)", text
            )
        ]
    if named_clouds and any(name != cloud_name.lower() for name in named_clouds):
        return False
    return True


def _run_anyscale_command(args):
    """Run an anyscale CLI command with no stdin and raise if it exits non-zero.

    With no stdin, a prompt fails with Abort instead of hanging.
    """
    command = ["anyscale", *args]
    print(f"Running: {' '.join(command)}")
    result = subprocess.run(command, check=False, stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed with exit code {result.returncode}: {' '.join(command)}"
        )
    return True


def _strip_ansi(text):
    return re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)


def _delete_reported_cleanup_failure(output):
    """Return True if delete's output says cloud resource cleanup failed.

    cloud_controller.py logs that message and still deletes the record, exiting
    0. Allow for ANSI colouring and line wrapping by stripping escapes and
    collapsing whitespace before matching.
    """
    text = re.sub(r"\s+", " ", _strip_ansi(output))
    return bool(re.search(r"failed to clean up\b.*?\bresources\b", text, re.IGNORECASE))


def _register_aws_cloud(cloud_name, stdout_dict):
    """Register an AWS cloud using the public anyscale cloud register command."""
    args = ["cloud", "register", "--provider", "aws", "--name", cloud_name]
    _add_option(args, "--region", stdout_dict.get("region"))
    _add_option(args, "--vpc-id", stdout_dict.get("vpc-id"))
    _add_option(args, "--subnet-ids", stdout_dict.get("subnet-ids"))
    _add_option(args, "--file-storage-id", stdout_dict.get("efs-id"))
    _add_option(args, "--anyscale-iam-role-id", stdout_dict.get("anyscale-iam-role-id"))
    _add_option(args, "--instance-iam-role-id", stdout_dict.get("instance-iam-role-id"))
    _add_option(args, "--security-group-ids", stdout_dict.get("security-group-ids"))
    _add_option(args, "--cloud-storage-bucket-name", stdout_dict.get("s3-bucket-id"))
    _add_option(args, "--memorydb-cluster-id", stdout_dict.get("memorydb-cluster-id"))
    _add_option(args, "--external-id", stdout_dict.get("external-id"))
    # functional_verify is left off until the service check is ready. To turn it
    # on, add ["--functional-verify", "workspace,service"].
    args.append("--yes")
    _run_anyscale_command(args)


def _register_gcp_cloud(cloud_name, stdout_dict):
    """Register a GCP cloud using the public anyscale cloud register command."""
    args = ["cloud", "register", "--provider", "gcp", "--name", cloud_name]
    _add_option(args, "--region", stdout_dict.get("region"))
    _add_option(args, "--project-id", stdout_dict.get("project-id"))
    _add_option(args, "--vpc-name", stdout_dict.get("vpc-name"))
    _add_option(args, "--subnet-names", stdout_dict.get("subnet-names"))
    _add_option(args, "--file-storage-id", stdout_dict.get("filestore-instance-id"))
    _add_option(args, "--filestore-location", stdout_dict.get("filestore-location"))
    _add_option(
        args,
        "--anyscale-service-account-email",
        stdout_dict.get("anyscale-service-account-email"),
    )
    _add_option(
        args,
        "--instance-service-account-email",
        stdout_dict.get("instance-service-account-email"),
    )
    _add_option(args, "--provider-name", stdout_dict.get("provider-name"))
    _add_option(
        args, "--firewall-policy-names", stdout_dict.get("firewall-policy-names")
    )
    _add_option(
        args,
        "--cloud-storage-bucket-name",
        stdout_dict.get("cloud-storage-bucket-name"),
    )
    # functional_verify is left off until the service check is ready. To turn it
    # on, add ["--functional-verify", "workspace,service"].
    args.append("--yes")
    _run_anyscale_command(args)


def _verify_cloud(cloud_name, functional_verify):
    """Verify a cloud with CloudController directly.

    In Anyscale CLI 0.26.125 the `anyscale cloud verify` command returns
    CloudController().verify_cloud(...), but Click ignores command return
    values and exits 0, so a failed verification looks like a pass. Call the
    controller here and treat anything except True as a failure.
    """
    from anyscale.controllers.cloud_controller import CloudController

    old_stdin = sys.stdin
    sys.stdin = open(os.devnull, "r")
    try:
        verified = CloudController().verify_cloud(
            cloud_name=cloud_name,
            cloud_id=None,
            functional_verify=functional_verify,
            strict=True,
            yes=True,
        )
    finally:
        sys.stdin.close()
        sys.stdin = old_stdin
    if verified is not True:
        raise RuntimeError(f"CloudController.verify_cloud returned {verified!r}")


def _delete_cloud(cloud_name, ignore_not_found=False):
    """Delete a cloud using the public anyscale cloud delete command.

    Always captures and prints the delete output, with no stdin so prompts
    abort. Returns "deleted", "not_found" (only when ignore_not_found is set
    and the error is the cloud-name lookup 404), or "cleanup_failed" when the
    CLI logged a resource cleanup failure but exited 0.
    """
    command = ["anyscale", "cloud", "delete", "--name", cloud_name, "--yes"]
    print(f"Running: {' '.join(command)}")
    result = subprocess.run(
        command,
        check=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )
    stdout = result.stdout or ""
    stderr = result.stderr or ""
    if stdout:
        print(stdout, end="")
    if stderr:
        print(stderr, end="", file=sys.stderr)
    output = f"{stdout}\n{stderr}"
    if result.returncode != 0:
        if ignore_not_found and _is_cloud_not_found(output, cloud_name):
            print("Cloud record not found; there is nothing to delete.")
            return "not_found"
        raise RuntimeError(
            f"Command failed with exit code {result.returncode}: {' '.join(command)}"
        )
    if _delete_reported_cleanup_failure(output):
        return "cleanup_failed"
    return "deleted"


def _empty_s3_bucket(bucket_name, failures):
    """Delete every object version and delete marker in an S3 bucket.

    Records exceptions and per-object errors S3 returns in delete_objects'
    Errors list as failures so the caller still destroys the Terraform state.
    """
    print(f"Emptying s3 bucket {bucket_name}...")
    try:
        s3_client = boto3.client("s3")
        object_response_paginator = s3_client.get_paginator("list_object_versions")
        delete_marker_list = []
        version_list = []
        for object_response_itr in object_response_paginator.paginate(
            Bucket=bucket_name
        ):
            if "DeleteMarkers" in object_response_itr:
                for delete_marker in object_response_itr["DeleteMarkers"]:
                    delete_marker_list.append(
                        {
                            "Key": delete_marker["Key"],
                            "VersionId": delete_marker["VersionId"],
                        }
                    )

            if "Versions" in object_response_itr:
                for version in object_response_itr["Versions"]:
                    version_list.append(
                        {"Key": version["Key"], "VersionId": version["VersionId"]}
                    )

        delete_error_count = 0
        for i in range(0, len(delete_marker_list), 1000):
            response = s3_client.delete_objects(
                Bucket=bucket_name,
                Delete={"Objects": delete_marker_list[i : i + 1000], "Quiet": True},
            )
            print(response)
            for error in response.get("Errors") or []:
                delete_error_count += 1
                failures.append(
                    f"Failed to delete S3 object {error.get('Key', '<unknown>')} "
                    f"(version {error.get('VersionId', '<unknown>')}) from bucket "
                    f"{bucket_name}: {error.get('Code', '<unknown>')} "
                    f"{error.get('Message', '')}".strip()
                )

        for i in range(0, len(version_list), 1000):
            response = s3_client.delete_objects(
                Bucket=bucket_name,
                Delete={"Objects": version_list[i : i + 1000], "Quiet": True},
            )
            print(response)
            for error in response.get("Errors") or []:
                delete_error_count += 1
                failures.append(
                    f"Failed to delete S3 object {error.get('Key', '<unknown>')} "
                    f"(version {error.get('VersionId', '<unknown>')}) from bucket "
                    f"{bucket_name}: {error.get('Code', '<unknown>')} "
                    f"{error.get('Message', '')}".strip()
                )

        if delete_error_count:
            print(
                f"Error emptying s3 bucket {bucket_name}: "
                f"{delete_error_count} object(s) could not be deleted"
            )
        else:
            print(f"S3 bucket {bucket_name} emptied successfully")
    except Exception as e:
        failures.append(f"Emptying S3 bucket {bucket_name} failed: {e}")
        print(f"Error emptying s3 bucket {bucket_name}: {e}")


def _empty_gcp_bucket(bucket_name, failures, storage):
    """Delete every object in a GCP storage bucket."""
    try:
        print(f"Emptying bucket {bucket_name}...")
        storage_client = storage.Client()
        bucket = storage_client.bucket(bucket_name)
        blobs = bucket.list_blobs()
        for blob in track(blobs, description=f"Emptying bucket {bucket_name}"):
            blob.delete()
    except Exception as e:
        failures.append(f"Emptying bucket {bucket_name} failed: {e}")
        print(f"Error emptying bucket {bucket_name}: {e}")


def _cleanup_after_apply(
    provider,
    cloud_name,
    registration_attempted,
    registration_failed,
    bucket_name,
    empty_bucket,
    tf,
    failures,
):
    """Try cloud deletion, bucket emptying and Terraform destroy.

    Returns True if the destroy succeeded.
    """
    if registration_attempted:
        ## Delete the cloud. Registration can fail after it created the cloud
        ## record (the CLI tries to remove it, but that cleanup call can fail),
        ## so also try to delete after a failed registration and accept
        ## "not found".
        try:
            print("Deleting cloud...")
            delete_result = _delete_cloud(
                cloud_name, ignore_not_found=registration_failed
            )
            if delete_result == "deleted":
                print("Cloud deleted successfully")
            elif delete_result == "cleanup_failed":
                failures.append(
                    "Cloud deletion reported a resource cleanup failure; resources "
                    f"may be left in the cloud account for cloud {cloud_name}."
                )
                print(
                    "Error deleting cloud: the CLI reported a resource cleanup "
                    "failure; resources may be left in the cloud account."
                )
        except KeyboardInterrupt:
            failures.append(
                f"Interrupted by Ctrl-C during cloud deletion; the cloud {cloud_name} "
                "may still exist in Anyscale and must be deleted by hand with "
                f"`anyscale cloud delete --name {cloud_name}`."
            )
            print("Interrupted during cloud deletion; the cloud may still exist.")
        except Exception as e:
            failures.append(
                f"Cloud deletion failed: {e}. The cloud {cloud_name} may still exist "
                "in Anyscale and must be deleted by hand with "
                f"`anyscale cloud delete --name {cloud_name}`."
            )
            print(f"Error deleting cloud: {e}")

    if bucket_name is not None:
        try:
            empty_bucket(bucket_name, failures)
        except KeyboardInterrupt:
            failures.append(
                f"Interrupted by Ctrl-C while emptying bucket {bucket_name}; the "
                "bucket may still contain objects."
            )
            print(f"Interrupted while emptying bucket {bucket_name}.")

    resources_destroyed = False
    try:
        print(f"Destroying {provider.lower()} terraform...")
        return_code, destroy_stdout, destroy_stderr = tf.destroy(
            force=IsNotFlagged, auto_approve=IsFlagged
        )
    except KeyboardInterrupt:
        failures.append(
            f"Interrupted by Ctrl-C during Terraform destroy; resources created by "
            f"Terraform may remain in {provider}."
        )
        print(
            "Interrupted during Terraform destroy; resources created by Terraform "
            "may remain."
        )
    except Exception as e:
        failures.append(f"Terraform destroy raised an error: {e}")
        print(f"Error destroying Terraform: {e}")
    else:
        if return_code != 0:
            failures.append(f"Terraform destroy failed: {destroy_stderr}")
            print(f"Error destroying Terraform: {destroy_stderr}")
        else:
            resources_destroyed = True
            print(f"Destroyed Terraform successfully {destroy_stdout}")

    return resources_destroyed


def _run_after_apply(
    provider,
    cloud_name,
    stdout_dict,
    wait_before_register,
    register_cloud,
    functional_verify,
    bucket_name,
    empty_bucket,
    tf,
):
    """Run registration and verification after apply, then always clean up.

    Cleanup (cloud deletion, bucket emptying and Terraform destroy) runs in a
    finally block, so a Ctrl-C during a wait or a failure still tries it, and
    the failure summary follows. A second Ctrl-C during cleanup is recorded and
    the summary says what may remain.
    """
    failures = []
    registration_attempted = False
    registration_failed = False

    try:
        if wait_before_register:
            print(f"Waiting for {provider} to ready...")
            for i in track(
                range(wait_before_register),
                description=f"Waiting for {provider} to ready...",
            ):
                time.sleep(1)

        if stdout_dict is None:
            failures.append(
                "Could not find the cloud registration command in the Terraform output"
            )
            print(
                "Error: could not find the cloud registration command in the "
                "Terraform output; skipping cloud registration, verification, cloud "
                "deletion and bucket emptying."
            )
        else:
            print(f"Registering {provider.lower()} cloud...")
            registration_attempted = True
            registration_failed = True
            try:
                register_cloud(cloud_name, stdout_dict)
                registration_failed = False
                print("Cloud registered successfully")
            except Exception as e:
                failures.append(f"{provider} cloud registration failed: {e}")
                print(f"Error registering {provider.lower()} cloud: {e}")

            if not registration_failed:
                try:
                    # pause for 3 min to wait for Anyscale to be ready
                    for i in track(
                        range(60 * 3), description="Waiting for Anyscale to ready..."
                    ):
                        time.sleep(1)
                    _verify_cloud(cloud_name, functional_verify=functional_verify)
                except Exception as e:
                    failures.append(f"Cloud verification failed: {e}")
                    print(f"Error verifying cloud: {e}")
    except KeyboardInterrupt:
        failures.append(
            "Interrupted by Ctrl-C; cleanup and Terraform destroy were still tried"
        )
        print(
            "Interrupted by Ctrl-C; continuing with cleanup and Terraform destroy..."
        )
    except BaseException as e:
        # BaseException, so that a sys.exit() in a library is reported too.
        failures.append(f"Unexpected error after apply: {type(e).__name__}: {e}")
        print(f"Unexpected error: {e}; continuing with cleanup and destroy...")
    finally:
        resources_destroyed = _cleanup_after_apply(
            provider,
            cloud_name,
            registration_attempted,
            registration_failed,
            bucket_name,
            empty_bucket,
            tf,
            failures,
        )
    _exit_if_failed(failures, resources_destroyed=resources_destroyed)


def _exit_if_failed(failures, resources_destroyed):
    """Print every failure and exit non-zero if any step failed."""
    if not failures:
        return
    lines = ["The run failed:", *(f"- {failure}" for failure in failures)]
    if resources_destroyed:
        lines.append("The resources created by Terraform were destroyed.")
    else:
        lines.append(
            "Terraform destroy did not succeed, so resources created by Terraform "
            "may still exist."
        )
    print("\n".join(lines), file=sys.stderr)
    sys.exit(1)


def start_aws_test(branch_name: str, local_path: str):
    # If you have some error like "destination path 'terraform-aws-anyscale-cloudfoundation-modules' already exists and is not an empty directory",  # noqa: E501
    # remove the terraform-aws-anyscale-cloudfoundation-modules folder and run this script again.  # noqa: E501
    # "sudo rm -r terraform-aws-anyscale-cloudfoundation-modules"
    print("Starting aws test...")

    if local_path:
        print("Using local path...")
        working_dir = local_path
    else:
        print("Cloning the repo...")
        repo_url = "https://github.com/anyscale/terraform-aws-anyscale-cloudfoundation-modules/"
        subprocess.check_call(["git", "clone", repo_url])
        # Checkout to a specific branch
        subprocess.check_call(
            ["git", "checkout", branch_name],
            cwd="terraform-aws-anyscale-cloudfoundation-modules",
        )
        working_dir = "terraform-aws-anyscale-cloudfoundation-modules/test/anyscale-v2-e2e-public-test"  # noqa: E501

    tf = Terraform(
        working_dir=working_dir,
        variables=_get_terraform_anyscale_v2_e2e_public_vars_aws(),
    )
    tf.init()
    print(
        "Applying anyscale_v2_e2e_public aws terraform... (It will take about 2~5 minutes)"  # noqa: E501
    )
    # To debug, we can add capture_output=False to see the stdout, in which case the stdout will be None.  # noqa: E501
    return_code, stdout, stderr = tf.apply(skip_plan=True)
    if return_code != 0:
        raise RuntimeError(
            f"Error applying anyscale_v2_e2e_public aws terraform: {stderr}"
        )
    _ignore_output_errors()
    print(f"Applied anyscale_v2_e2e_public aws result: {stdout}")

    ## Register the cloud, verify it, clean up, and destroy Terraform.
    cloud_name = (
        f"test_terraform_anyscale_v2_e2e_public_aws_{datetime.now().isoformat()}"
    )
    stdout_dict = _parse_registration_command(stdout)
    print(f"Parsed stdout_dict: {stdout_dict}")
    bucket_name = stdout_dict.get("s3-bucket-id") if stdout_dict is not None else None
    _run_after_apply(
        provider="AWS",
        cloud_name=cloud_name,
        stdout_dict=stdout_dict,
        wait_before_register=0,
        register_cloud=_register_aws_cloud,
        functional_verify="workspace,service",
        bucket_name=bucket_name,
        empty_bucket=_empty_s3_bucket,
        tf=tf,
    )


def start_gcp_test(
    branch_name: str,
    local_path: str,
    gcp_billing_id: str,
    anyscale_org_id: str,
    root_folder_number: str,
):
    # Imported here so an AWS-only run does not need google-cloud-storage.
    from google.cloud import storage

    if local_path:
        print("Using local path...")
        working_dir = local_path
    else:
        print("Cloning the repo...")
        repo_url = "https://github.com/anyscale/terraform-google-anyscale-cloudfoundation-modules/"
        subprocess.check_call(["git", "clone", repo_url])
        # Checkout to a specific branch
        subprocess.check_call(
            ["git", "checkout", branch_name],
            cwd="terraform-google-anyscale-cloudfoundation-modules",
        )
        working_dir = "terraform-google-anyscale-cloudfoundation-modules/test/anyscale-v2-e2e-public-test"  # noqa: E501  # noqa: E501

    tf = Terraform(
        working_dir=working_dir,
        variables=_get_terraform_anyscale_v2_e2e_public_vars_gcp(
            gcp_billing_id, anyscale_org_id, root_folder_number
        ),
    )
    tf.init()
    print(
        "Applying anyscale_v2_e2e_public gcp terraform... (It will take about 10 minutes)"  # noqa: E501
    )
    # To debug, we can add capture_output=False to see the stdout, in which case the stdout will be None.  # noqa: E501
    return_code, stdout, stderr = tf.apply(skip_plan=True)
    if return_code != 0:
        raise RuntimeError(
            f"Error applying anyscale_v2_e2e_public gcp terraform: {stderr}"
        )
    _ignore_output_errors()
    print(f"Applied anyscale_v2_e2e_public gcp result: {stdout}")

    ## Register the cloud, verify it, clean up, and destroy Terraform.
    cloud_name = (
        f"test_terraform_anyscale_v2_e2e_public_gcp_{datetime.now().isoformat()}"
    )
    stdout_dict = _parse_registration_command(stdout)
    print(f"Parsed stdout_dict: {stdout_dict}")
    bucket_name = (
        stdout_dict.get("cloud-storage-bucket-name")
        if stdout_dict is not None
        else None
    )
    _run_after_apply(
        provider="GCP",
        cloud_name=cloud_name,
        stdout_dict=stdout_dict,
        wait_before_register=60 * 1,
        register_cloud=_register_gcp_cloud,
        functional_verify="workspace",
        bucket_name=bucket_name,
        empty_bucket=lambda bucket, failures: _empty_gcp_bucket(
            bucket, failures, storage
        ),
        tf=tf,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cloud-provider",
        "-c",
        required=True,
        type=str.lower,
        dest="cloudProvider",
        help="The cloud provider to use",
    )
    parser.add_argument(
        "--gcp-billing-id",
        "-g",
        type=str,
        dest="gcpBillingId",
        help="The GCP billing id to use",
    )
    parser.add_argument(
        "--anyscale-org-id",
        "-o",
        type=str,
        dest="anyscaleOrgId",
        help="The Anyscale org id to use",
    )
    parser.add_argument(
        "--root-folder-number",
        "-r",
        type=str,
        dest="rootFolderNumber",
        help="The root folder number to use",
    )
    argGroup = parser.add_mutually_exclusive_group(required=True)
    argGroup.add_argument(
        "--branch-name",
        "-b",
        type=str,
        dest="branchName",
        help="The branch name to use",
    )
    argGroup.add_argument(
        "--local_path",
        "-l",
        type=str,
        dest="localPath",
        help="The local path to use",
    )
    # branch_name = input("What is your branch name? ")
    args, _ = parser.parse_known_args()
    cloud_provider = args.cloudProvider
    branch_name = args.branchName
    local_path = args.localPath

    if cloud_provider == "aws":
        start_aws_test(branch_name, local_path)
    elif cloud_provider == "gcp":
        gcp_billing_id = args.gcpBillingId
        if not gcp_billing_id:
            raise RuntimeError(
                "Please provide the GCP billing id with --gcp-billing-id"
            )
        anyscale_org_id = args.anyscaleOrgId
        if not anyscale_org_id:
            raise RuntimeError(
                "Please provide the Anyscale org id with --anyscale-org-id"
            )
        root_folder_number = args.rootFolderNumber
        if not root_folder_number:
            raise RuntimeError(
                "Please provide the root folder number with --root-folder-number"
            )
        start_gcp_test(
            branch_name, local_path, gcp_billing_id, anyscale_org_id, root_folder_number
        )
    else:
        raise RuntimeError(f"Unsupported cloud provider: {cloud_provider}")
