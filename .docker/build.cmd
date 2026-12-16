:; exec sh "$(dirname "$0")/build.sh" "$@"
@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "render="
set "target=local"
if "%~1"=="--render" set "render=1"
if "%~1"=="--editor" (
  set "target=editor"
  set "ZUFE_QUARTO_IMAGE=zufe-quarto:editor"
)
if not "%~1"=="" if not "%~1"=="--render" if not "%~1"=="--editor" goto usage
if not "%~2"=="" goto usage
pushd "%~dp0.." || exit /b 1
set "status=1"
where docker >nul 2>&1
if errorlevel 1 (
  echo Docker CLI not found. Install Docker and check PATH. >&2
  goto done
)
set "server="
for /f "delims=" %%P in ('docker version --format "{{.Server.Os}}/{{.Server.Arch}}"') do set "server=%%P"
if not defined server (
  echo Cannot reach Docker. Start Docker Desktop or Docker Engine and check the active context. >&2
  goto done
)
set "platform=%DOCKER_DEFAULT_PLATFORM%"
if not defined platform set "platform=%server%"
if "%platform%"=="linux/amd64" goto platform_ready
if "%platform%"=="linux/arm64" goto platform_ready
echo Unsupported Docker platform: %platform% >&2
goto done
:platform_ready
if defined render (
  call docker compose version >nul 2>&1
  if errorlevel 1 (
    echo Docker Compose is required for --render. Install the Compose plugin and run docker compose version. >&2
    goto done
  )
)
set "base_image="
for /f "tokens=1,* delims==" %%A in ('findstr /b /c:"ARG BASE_IMAGE=" ".docker\Dockerfile.local"') do set "base_image=%%B"
if not defined base_image goto unpinned
if "%base_image:~0,8%"=="ghcr.io/" set "base_image=%base_image:~8%"
if not "%base_image%"=="base" if "%base_image:@sha256:=%"=="%base_image%" goto unpinned
set "digest=%base_image:*@=%"
if "%base_image%"=="base" set "digest=base"
set "local_base=zufe-quarto-base:local@%digest%"
set "image=%ZUFE_QUARTO_IMAGE%"
if not defined image set "image=zufe-quarto:local"
if not "%~1"=="--editor" goto select_base
set "editor_platform="
for /f "delims=" %%P in ('docker image inspect --format "{{.Os}}/{{.Architecture}}" "%image%" 2^>nul') do set "editor_platform=%%P"
if not "%editor_platform%"=="%platform%" goto select_base
call docker run --rm --pull never --network none --platform "%platform%" --mount "type=bind,source=%CD%\.docker,target=/inputs,readonly" -w /inputs --entrypoint sha256sum "%image%" --check --status "/opt/zufe/inputs-%digest%.sha256"
if errorlevel 1 goto select_base
echo Using verified editor image: %image%
set "status=0"
goto done
:select_base
if "%base_image%"=="base" (
  echo Building the bundled Quarto and Typst base from source.
  set "selected=base"
  goto runtime
)
set "selected="
set "registry_error="
if defined ZUFE_BASE_REGISTRY (
  call :cached "%ZUFE_BASE_REGISTRY%"
) else (
  for /f "usebackq eol=# delims=" %%R in (".docker\registries.txt") do if not defined selected if not defined registry_error call :cached "%%R"
)
if defined registry_error goto done
if defined selected goto build
for /f "delims=" %%P in ('docker image inspect --format "{{.Os}}/{{.Architecture}}" "%local_base%" 2^>nul') do if "%%P"=="%platform%" set "selected=%local_base%"
if defined selected goto build
if not defined ZUFE_BASE_REGISTRY (
  where curl >nul 2>&1
  if errorlevel 1 (
    echo Install curl for automatic selection or set ZUFE_BASE_REGISTRY. >&2
    goto done
  )
)
if defined ZUFE_BASE_REGISTRY (
  call :pull "%ZUFE_BASE_REGISTRY%"
) else (
  for /f "usebackq eol=# delims=" %%R in (".docker\registries.txt") do if not defined selected call :pull "%%R"
)
if defined selected goto build
echo No base image available. Check the Docker proxy or set ZUFE_BASE_REGISTRY. >&2
goto done
:build
call docker tag "%selected%" zufe-quarto-base:local
if errorlevel 1 goto done
set "short_ref="
for /f "delims=" %%P in ('docker image inspect --format "{{.Os}}/{{.Architecture}}" "%local_base%" 2^>nul') do if "%%P"=="%platform%" set "short_ref=1"
if defined short_ref (
  if not "%selected%"=="%local_base%" call docker image rm "%selected%"
  if errorlevel 1 goto done
  set "selected=%local_base%"
) else (
  echo Keeping the registry reference for digest validation on this Docker image store.
)
echo Using verified base: zufe-quarto-base:local for %platform%.
:runtime
rem Keep the build on the current daemon, where the verified base is stored.
set "BUILDX_BUILDER="
call docker build --platform "%platform%" --target "%target%" --build-arg "BASE_REF=%selected%" --file .docker/Dockerfile.local --tag "%image%" .
set "status=%errorlevel%"
if not "%status%"=="0" goto done
if not defined render goto done
call docker compose -f .docker/compose.yaml run --rm render
set "status=%errorlevel%"
:done
popd
exit /b %status%
:usage
echo Usage: .docker\build.cmd [--render] >&2
exit /b 2
:unpinned
echo Dockerfile.local must select the base stage or pin BASE_IMAGE by digest. >&2
goto done
:cached
if "%~1"=="ghcr.io" goto cache_query
if "%~1"=="ghcr.nju.edu.cn" goto cache_query
if "%~1"=="m.daocloud.io/ghcr.io" goto cache_query
echo Unsupported registry: %~1 >&2
set "registry_error=1"
exit /b 0
:cache_query
for /f "delims=" %%P in ('docker image inspect --format "{{.Os}}/{{.Architecture}}" "%~1/%base_image%" 2^>nul') do if "%%P"=="%platform%" set "selected=%~1/%base_image%"
exit /b 0
:pull
set "registry=%~1"
echo Checking registry endpoint: %registry% ^(6 seconds maximum^)
for /f "tokens=1 delims=/" %%H in ("%registry%") do set "probe_host=%%H"
set "probe_file=%TEMP%\zufe-registry-%RANDOM%-%RANDOM%.txt"
call curl --disable --silent --show-error --connect-timeout 6 --max-time 6 --output NUL --write-out "%%%%{http_code}" "https://%probe_host%/v2/" > "%probe_file%" 2>nul
set "probe_exit=%errorlevel%"
set "probe_status="
set /p probe_status=<"%probe_file%"
del /q "%probe_file%" >nul 2>&1
if not "%probe_exit%"=="0" goto probe_failed
if "%probe_status%"=="200" goto download
if "%probe_status%"=="401" goto download
:probe_failed
echo Registry probe failed: %registry% ^(curl %probe_exit%, HTTP %probe_status%^). >&2
if not defined ZUFE_BASE_REGISTRY exit /b 0
echo Trying the explicitly selected registry through Docker. >&2
:download
echo Pulling pinned base %registry%/%base_image% for %platform%. Image layers may take several minutes.
call docker pull --platform "%platform%" "%registry%/%base_image%"
if errorlevel 1 (
  echo Docker could not pull the pinned image from %registry%. >&2
) else (
  set "selected=%registry%/%base_image%"
)
exit /b 0
