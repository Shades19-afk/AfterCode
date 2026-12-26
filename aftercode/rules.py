"""First match wins per log line. Keep specific signatures above wrappers."""

import re
from dataclasses import dataclass
from typing import Literal, Protocol

Kind = Literal["cause", "wrapper", "termination", "warning", "unknown"]


class Parser(Protocol):
    def match(self, text: str) -> str | None: ...


@dataclass(frozen=True)
class Signature:
    pattern: re.Pattern[str]

    def match(self, text: str) -> str | None:
        hit = self.pattern.search(text)
        return hit.group(0) if hit else None


@dataclass(frozen=True)
class Rule:
    id: str
    stage: str
    title: str
    parser: Parser
    explanation: str
    cause: str
    solution: str
    verify: str
    kind: Kind


def rule(
    code: str,
    stage: str,
    title: str,
    pattern: str,
    explanation: str,
    cause: str,
    solution: str,
    verify: str,
    kind: Kind = "cause",
) -> Rule:
    return Rule(
        code,
        stage,
        title,
        Signature(re.compile(pattern, re.IGNORECASE)),
        explanation,
        cause,
        solution,
        verify,
        kind,
    )


RULES = (
    rule(
        "runtime.version",
        "Install",
        "Runtime version mismatch",
        r"\bEBADENGINE\b|unsupported (?:engine|runtime|node(?:\.js)? version)|incompatible with this module|requires (?:a different )?python\b|node(?:\.js)? version .{0,90}(?:required|not supported|incompatible)|not compatible with your version of node|ERR_PNPM_UNSUPPORTED_ENGINE",
        "The runtime does not meet a declared version requirement.",
        "The runner may use a different runtime than the package expects.",
        "Compare the reported version with the project's runtime constraints. Pin a compatible version in CI and deployment settings.",
        "Print the runtime version in the job and retry installation.",
    ),
    rule(
        "deps.conflict",
        "Install",
        "Dependency versions conflict",
        r"\bERESOLVE\b|unable to resolve dependency tree|conflicting peer dependency|resolutionimpossible|conflicting dependencies|ERR_PNPM_PEER_DEP_ISSUES|incompatible peer dependency|ERR_PNPM_OUTDATED_LOCKFILE|lockfile needs to be updated",
        "The resolver cannot satisfy the declared requirements and lock state.",
        "The requested versions or lockfile may disagree.",
        "Compare the conflicting constraints, align package versions and regenerate the lockfile with the project's package manager. Review the diff.",
        "Repeat the clean, locked install with the same runtime.",
    ),
    rule(
        "python.dependency",
        "Install",
        "Python package unavailable",
        r"no matching distribution found|could not find a version that satisfies|failed building wheel|could not build wheels|failed to build installable wheels",
        "Pip could not obtain a usable distribution or build a wheel.",
        "The package may lack a compatible distribution or a required build tool.",
        "Check the package index, Python version and platform tags. Inspect the first wheel compiler error for prerequisites.",
        "Install the pinned requirements in a fresh environment on the same platform.",
    ),
    rule(
        "deps.missing",
        "Install",
        "Dependency unavailable",
        r"ERR_PNPM_(?:FETCH_404|NO_MATCHING_VERSION)|npm (?:err!|error) (?:code )?E(?:404|TARGET)\b|couldn.t find (?:package|any versions for)|no matching version found|missing (?:required )?dependenc(?:y|ies)|command not found|: (?:\S+): not found\b|is not recognized as an internal",
        "A requested package, version or executable could not be located.",
        "A name, registry, install scope or executable path may be wrong.",
        "Check the requested name and version against the configured registry or executable path. Include build dependencies in the build stage.",
        "Retry the clean installation and the original step on the runner.",
    ),
    rule(
        "config.environment",
        "Configuration",
        "Required configuration missing",
        r"(?:missing|undefined|required|invalid|unset|not found) (?:required )?(?:environment variable|env var|env\b)|(?:environment variable|env var).{0,90}(?:not found|missing|required|not (?:set|defined)|undefined)|\b[A-Z][A-Z0-9_]+_(?:URL|KEY|TOKEN|SECRET|HOST|PASSWORD|PORT)\b (?:is )?(?:missing|required|undefined|not (?:set|defined))|KeyError: ['\x22][A-Z]+_[A-Z_]+['\x22]",
        "A configuration lookup failed or validation rejected an environment variable.",
        "The job may be missing a required setting in this environment.",
        "Check the variable name and scope in the runner's secret settings. Supply it at the required build or runtime step without printing its value.",
        "Validate presence without logging values, then repeat the failed step.",
    ),
    rule(
        "database.connection",
        "Database",
        "Database connection failed",
        r"P1001\b|can.t reach database server|could not connect to server|password authentication failed for user|connection to server .{0,120}failed|ECONNREFUSED.{0,80}:(?:5432|3306|27017|1433)\b|(?:database|postgres|mysql|psycopg|sqlalchemy|db connection).{0,90}(?:connection refused|connection failed|ECONNREFUSED|operationalerror)|failed to connect to (?:the )?(?:database|postgres|mysql)",
        "The database client could not open a session.",
        "Service readiness, endpoint, network access or authentication may be blocking the connection.",
        "Check service health, runner network access and secret bindings for the intended test database.",
        "Use a read-only connectivity check against the authorized test service before retrying.",
    ),
    rule(
        "database.migration",
        "Migration",
        "Schema migration failed",
        r"\bP30(?:09|18|06)\b|migration(?:s| \S+)? (?:has |have )?failed|failed to (?:run|apply) migrations?|alembic\.util\.exc|migrationerror|inconsistentmigrationhistory",
        "The migration runner reported a schema change failure.",
        "Applied migration history or schema prerequisites may differ from the expected state.",
        "Inspect the failing revision and migration history. Reproduce against a disposable copy before considering any schema changes.",
        "Apply the migration chain to a disposable test database and verify the resulting schema.",
    ),
    rule(
        "resource.memory",
        "Runner",
        "Memory exhausted",
        r"out of memory|heap limit|oomkilled|memoryerror\b|cannot allocate memory|memory limit exceeded|java\.lang\.OutOfMemoryError",
        "The process reported an allocation failure or memory limit.",
        "Peak usage may exceed the runner or process limit.",
        "Measure peak memory and compare it with process and container limits. Reduce worker concurrency before increasing resources.",
        "Repeat the same workload and check peak usage and exit status.",
    ),
    rule(
        "resource.timeout",
        "Runner",
        "Time limit reached",
        r"timed out|timeout(?:error| exceeded)|deadline exceeded|exceeded the maximum execution time|build timeout|execution time limit",
        "A step exceeded a time limit.",
        "A slow operation or blocked dependency may have exhausted the time budget.",
        "Locate the last progressing step and check dependency availability. Fix stalls before adjusting the timeout.",
        "Repeat with step timings and confirm completion inside the original budget.",
    ),
    rule(
        "python.import",
        "Build",
        "Python import failed",
        r"ModuleNotFoundError:|ImportError:|no module named",
        "Python could not load a module or symbol.",
        "The active environment, module path or installed export may differ from the code's expectations.",
        "Check the package in the job's Python environment, the working directory and the imported name. Check for circular imports.",
        "Repeat the import and original test or build in a fresh matching environment.",
    ),
    rule(
        "import.invalid",
        "Build",
        "Invalid import",
        r"attempted import error|is not exported (?:by|from)|has no exported member|has no default export|does not provide an export|export .{1,100}doesn.t exist|TS(?:2305|1192|2614|2459)\b",
        "The requested symbol is unavailable from the selected module.",
        "The import name, default versus named syntax or dependency version may differ.",
        "Compare the import with the actual exports of the installed version. Correct the symbol or import syntax.",
        "Repeat type checking and the production build.",
    ),
    rule(
        "module.missing",
        "Build",
        "Module could not be resolved",
        r"module not found|cannot find (?:package|module)|can.t resolve|failed to resolve import|could not resolve ['\x22]|ERR_MODULE_NOT_FOUND|TS2307\b",
        "The resolver could not locate a referenced module.",
        "A dependency, path alias or case-sensitive filename may be missing in CI.",
        "Check the import spelling and filename case, workspace dependencies and resolver aliases. Declare any missing direct dependency.",
        "Repeat the clean install and build on the same operating system.",
    ),
    rule(
        "typescript.compile",
        "Build",
        "TypeScript compilation failed",
        r"\b(?:error )?TS\d{4,5}\b|type error:|typescript (?:compilation )?error",
        "The compiler rejected a source expression or declaration.",
        "A type, declaration or compiler setting may be incompatible.",
        "Inspect the reported diagnostic and surrounding types. Align the declaration and usage without disabling checks.",
        "Run the project's type check with its pinned compiler and rebuild.",
    ),
    rule(
        "tests.failed",
        "Test",
        "Unit test failure",
        r"\bFAILED\s+\S+\.py::|(?:^|\s)FAIL\s+\S+\.[cm]?[jt]sx?\b|\b[1-9]\d* failed\b|assertionerror\b|test files\s+\d+ failed|(?:error collecting|errors? during collection)\b",
        "The test runner reported a failed test, assertion or collection error.",
        "Observed behavior or test setup may differ from the expectation.",
        "Inspect the first failing assertion or collection error. Compare expected and actual behavior and isolate fixture state.",
        "Rerun the affected test in isolation, then run the full suite unchanged.",
    ),
    rule(
        "deploy.configuration",
        "Deploy",
        "Deployment configuration mismatch",
        r"no output directory|output directory .{0,90}(?:not found|does not exist)|invalid (?:deployment configuration|vercel\.json)|vercel\.json.{0,90}(?:invalid|schema)|framework preset .{0,50}mismatch|could not find a production build|routes cannot be present|no next\.js version detected|couldn.t find any .pages. or .app. directory",
        "Deployment settings or generated artifacts do not meet the host's requirements.",
        "The configured project root, framework preset or output path may disagree with the build.",
        "Compare host settings with the actual project root, framework and build artifacts. Validate the deployment configuration.",
        "Check the built directory and run an authorized preview validation.",
    ),
    rule(
        "docker.build",
        "Docker",
        "Container build failed",
        r"failed to (?:read dockerfile|compute cache key|calculate checksum|resolve source metadata)|dockerfile parse error|COPY failed|pull access denied|failed to solve.{0,120}(?:not found|no such file|denied)",
        "The container builder could not resolve an input or instruction.",
        "The build context, Dockerfile syntax, image access or ignored paths may be incorrect.",
        "Inspect the first failing instruction, its paths relative to the build context and image access settings.",
        "Rebuild the affected stage in an isolated runner with the same context.",
    ),
    rule(
        "docker.exit",
        "Docker",
        "Docker step stopped",
        r"failed to solve|did not complete successfully|returned a non-zero code|executor failed running",
        "The container builder reported an unsuccessful step.",
        "The exit message alone does not identify the underlying failure.",
        "Inspect the command output above the failed layer and collect plain build progress.",
        "Repeat the layer in an isolated build with full logs.",
        "wrapper",
    ),
    rule(
        "build.script",
        "Build",
        "Requested script is missing",
        r"missing script:|ERR_PNPM_NO_SCRIPT|command [\x22']build[\x22'] not found",
        "The package manager could not find a script in the selected workspace.",
        "The configured command may refer to the wrong package or an undeclared script.",
        "Check the package.json scripts in the job's working directory. Align the build command and workspace path.",
        "List the available package scripts and repeat the configured build in a test environment.",
    ),
    rule(
        "build.command",
        "Build",
        "Build command failed",
        r"failed to compile|build (?:failed|error)|error during build|command .{0,120}(?:exited (?:with )?(?:code )?[1-9]|failed)|command failed|ELIFECYCLE|npm (?:err!|error) (?:code [1-9]|command failed)|next\.js build worker exited",
        "The build tool reported an unsuccessful command.",
        "The command summary does not establish why execution stopped.",
        "Check the configured script, working directory and first diagnostic above this summary.",
        "Repeat the original build in an authorized test environment with full output.",
        "wrapper",
    ),
    rule(
        "pipeline.exit",
        "Pipeline",
        "Pipeline terminated",
        r"process completed with exit code [1-9]|exit (?:code|status)[: ]+?[1-9]|exited with (?:code|status) [1-9]|job failed|pipeline failed|deployment failed|##\[error\]process|operation was canceled",
        "The runner signaled failure or cancellation.",
        "The final status contains insufficient evidence to identify a cause.",
        "Collect the failed step's full output, including earlier stderr and runner events.",
        "Compare the step result and final pipeline status after investigation.",
        "termination",
    ),
    rule(
        "log.warning",
        "Unknown",
        "Warning reported",
        r"\bwarn(?:ing)?s?\b|##\[warning\]",
        "The log includes a warning.",
        "There is no established link to a failure.",
        "Review the warning separately from blocking diagnostics.",
        "Check whether the warning recurs on a successful run.",
        "warning",
    ),
    rule(
        "log.unknown",
        "Unknown",
        "Unclassified error",
        r"\b(?:error|failed|fatal|failure|exception|panic)\b|##\[error\]|::error\b",
        "The log includes an unrecognized failure signal.",
        "The available pattern does not establish a cause.",
        "Collect the surrounding step output and check the tool's diagnostic documentation.",
        "Reproduce the affected step with diagnostic logging and compare the first error.",
        "unknown",
    ),
)
