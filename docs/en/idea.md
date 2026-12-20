# ParadgmaControll

<sub>[Index](README.md) · [Português](../pt/ideia.md) · English</sub>

**Control your computer from anywhere. Send commands from your smartphone, let artificial intelligence carry out the tasks, and code wherever you are**

ParadgmaControll is an open source project for automating and managing computers using artificial intelligence and a multi-agent architecture.

The idea is to turn the smartphone into a smart control interface for the computer. The user sends requests in natural language, while ParadgmaControll interprets the goals, plans the operations and runs the tasks directly on the machine.

More than running individual commands, ParadgmaControll aims to let you delegate complete tasks, using specialized agents, local tools and autonomous planning.

## Overview

ParadgmaControll was designed to offer a simple experience:

1. Install ParadgmaControll on the computer.
2. Configure your artificial intelligence provider.
3. Choose the connection method: Tailscale or local network.
4. Start ParadgmaControll on the computer.
5. Open the interface in the smartphone's browser.
6. Send requests in natural language.
7. Follow the planning and execution of the tasks.

**The smartphone works as the control interface. The computer receives the requests and runs the operations.**

## How do I use it from the smartphone?

Once the connection is set up, just open the ParadgmaControll address in the phone's browser.

There is no need to install a dedicated mobile app.

The user will be able to request operations such as:

### Computer information

- Analyze my PC's configuration.
- How much RAM am I using?
- How much disk space do I have available?
- What is my processor model?
- Check the current CPU usage.
- Show the running processes.

### Applications

- Open Firefox.
- Open Visual Studio Code.
- Close Discord.
- Show the running applications.
- Open a given program.

### Browser

- Go to YouTube.
- Open my GitHub.
- Search for information about Python.
- Go to a specific address.
- Run a search on the internet.

### Files

- Look for PDF files in the Downloads folder.
- Find the largest files on the computer.
- Organize the files in a given folder.
- Locate a project by name.
- Identify duplicate files.

### System

- Take a screenshot.
- Check my internet connection.
- Check the battery level.
- Check the free space on the disks.
- Analyze the resources used by the system.

*The available operations will depend on the tools implemented, the operating system and the permissions granted.*

## Connection methods

ParadgmaControll offers two methods to connect the smartphone and the computer.

### 1. Tailscale — Remote connection

Tailscale is the recommended method for anyone who wants to control the computer from anywhere.

It creates a private network between the devices, so you can reach ParadgmaControll even when the smartphone and the computer are on different networks.

**Setup:**

1. Install [Tailscale](https://tailscale.com/) on the computer.
2. Install Tailscale on the smartphone.
3. Sign in to the same account on both devices.
4. Start Tailscale on both.
5. Enable MagicDNS and HTTPS certificates in the Tailscale admin console.
6. Start ParadgmaControll on the computer and publish it on the tailnet with `tailscale serve --bg 8000`.
7. Open the smartphone's browser and go to the computer's HTTPS address on the tailnet.

Example:

```text
https://meu-pc.minha-tailnet.ts.net
```

ParadgmaControll listens only on `127.0.0.1`; what exposes it, over HTTPS and only inside the tailnet, is `tailscale serve`. Details in [security.md](security.md#1-network).

**Usage example:**

You are away from home, using your smartphone's mobile data. Your computer stays on at home and connected to the internet.

You open ParadgmaControll in the browser, send a command and the computer runs the task remotely.

The devices do not need to be on the same Wi-Fi network.

### 2. Local network — Without Tailscale

If you would rather not use Tailscale, you can also reach ParadgmaControll directly over the local network.

With this method, the computer and the smartphone must be connected to the same Wi-Fi network or LAN.

**Setup:**

1. Connect the computer and the smartphone to the same network.
2. Enable LAN mode in the configuration (`network.mode = "lan"`) and set up an HTTPS certificate.
3. Start ParadgmaControll on the computer.
4. Open the computer's HTTPS address in the smartphone's browser.

Example:

```text
https://192.168.1.100:8000
```

The IP address and port are examples. HTTPS is required because the session cookie is `Secure`: without a certificate, login does not work.

**Limitation:** without Tailscale, the connection only works inside the local network. If you leave home and use mobile data, you will not be able to reach the computer with this method.

### Comparison of the methods

| Feature | Tailscale | Local network |
|---|---|---|
| Access from the smartphone | Yes | Yes |
| Remote access | Yes | No |
| Same Wi-Fi network | No | Yes |
| Mobile internet | Yes | No |
| Extra installation | Tailscale | No |
| Private communication | Yes | Depends on the network |

## Autonomous PC — Smart task delegation

One of ParadgmaControll's main goals is to let the user delegate complete tasks to the computer.

Instead of running individual commands, the system will be able to interpret goals, create plans and coordinate agents to carry out operations.

**Example request:**

> Find my Steam Agent project, open it in Visual Studio Code, analyze the code and identify possible problems.

ParadgmaControll will be able to organize the execution:

1. Locate the project.
2. Analyze the file structure.
3. Open the project in the editor.
4. Run the available checks.
5. Identify possible problems.
6. Consolidate the results.
7. Present a report to the user.

Execution should be accompanied by validation mechanisms, permissions and confirmation when needed.

## Task Planner — Task planning

The Task Planner turns requests into organized steps before execution.

Each task may contain:

- Main goal.
- Execution steps.
- Responsible agents.
- Required tools.
- Dependencies between operations.
- Execution state.
- Expected result.

This makes it possible to follow progress and identify at which step a failure happened.

## Multi-Agent Architecture

ParadgmaControll uses a multi-agent architecture with agents specialized in different responsibilities.

| Agent | Role | Responsibility |
|---|---|---|
| ASPAEL | Supervisor | Interprets requests, distributes tasks and supervises the other agents. |
| URIEL | Planner | Organizes goals into executable steps. |
| MARIEL | System | Queries the computer's information and resources. |
| GABRIEL | App | Manages applications. |
| RAZIEL | Browser | Automates operations in the browser. |
| ZADKIEL | File | Locates and manages files and folders. |
| HANIEL | Network | Runs network diagnostics and queries. |

Naming convention: each agent has a proper name ending in **-el**. The functional role (Supervisor, Planner, System...) is still used in the code and in the technical documentation.

The agents will be able to collaborate, share results and delegate subtasks as the operation requires.

## Workspaces — Specialized environments

ParadgmaControll may provide environments organized by purpose.

| Workspace | Responsibility |
|---|---|
| Developer | Projects, code, Git and IDEs. |
| System Admin | Processes, resources and PC settings. |
| File Manager | Files, directories and organization. |
| Research | Research, browser and information gathering. |
| Automation | Running and managing automations. |

Each workspace may have its own tools, agents, context and permissions.

## PC Memory — Contextual memory

The contextual memory proposal lets ParadgmaControll keep relevant information about previous tasks and projects.

Example:

> Continue the work I started yesterday on the Steam Agent project.

The system will be able to retrieve the authorized context, identify the previous state of the work and prepare to continue the task.

Memory must be under the user's control, allowing stored information to be viewed and deleted.

## Live PC Monitoring — Computer monitoring

The user will be able to follow the computer's information directly from the smartphone.

Planned information includes:

- CPU usage.
- RAM usage.
- Free disk space.
- Active processes.
- Running applications.
- Connection state.
- Operation history.

The goal is to give visibility into the computer even when the user is away from the machine.

## Permission Center — Permission control

Since ParadgmaControll runs operations directly on the computer, permission control is essential.

The system should let you define which operations can run automatically and which require authorization.

Examples:

| Operation | Suggested policy |
|---|---|
| Query PC information | Allowed |
| Open applications | Allowed |
| Query files | Allowed according to permissions |
| Modify files | Require authorization according to policy |
| Delete files | Require confirmation |
| Run administrative commands | Require confirmation |
| Shut down the computer | Require confirmation |

The user must be in control of the actions the agents perform.

## Execution History — Execution history

Each task should have an execution record.

Planned information:

- Original request.
- Execution plan.
- Agents involved.
- Tools used.
- Operations performed.
- Files modified.
- Errors found.
- Final result.

It is also desirable to implement recovery and rollback mechanisms for compatible operations.

## AI provider compatibility

ParadgmaControll was designed to integrate with different language model providers.

**Planned providers:**

- OpenAI
- Anthropic
- Google Gemini
- OpenRouter
- Ollama
- OpenAI-compatible APIs

Availability will depend on the integrations implemented and the configuration used.

## Integration with agent environments

The project also considers integrating with different agent development frameworks and environments.

- OpenCode
- Claude Code
- LangGraph
- Custom Python agents

OpenCode and Claude Code are optional integrations, not requirements for the basic computer control features.

## Proposed architecture

ParadgmaControll's architecture is organized into independent layers.

```text
                 SMARTPHONE / BROWSER
                          |
                          v
                 PARADGMACONTROLL INTERFACE (WEB MOBILE-FIRST)
                          |
                          v
                    API LAYER
                          |
                AUTHENTICATION
                PERMISSION SYSTEM
                          |
                          v
                ORCHESTRATOR AGENT
                          |
                    TASK PLANNER
                          |
             +------------+------------+
             |            |            |
             v            v            v
         SYSTEM        BROWSER        FILE
         AGENT          AGENT        AGENT
             |            |            |
             +------------+------------+
                          |
                          v
                 LOCAL EXECUTION ENGINE
                          |
                          v
                    COMPUTER
```

Communication between the smartphone and the computer can go through Tailscale or the local network.

The local execution engine will be responsible for making authorized tools and operations available to the agents.

## Security

Security is an important requirement because ParadgmaControll lets agents run operations directly on the computer.

Planned measures:

- User authentication.
- Permission control.
- Request validation.
- Protection of credentials and API keys.
- Rate limiting.
- Operation logging.
- Restrictions on command execution.
- Protection against prompt injection.
- Confirmation for sensitive operations.
- Tool isolation where applicable.

Remote access must not mean unrestricted access to the computer.

## Requirements

To use ParadgmaControll you need:

- A computer with a supported operating system.
- ParadgmaControll installed and running.
- A smartphone or browser.
- A network connection between the devices.
- Tailscale for remote access, or a shared local network.
- An AI provider configured for the features that depend on language models.

**Important:** the computer must stay on, connected to the network and running ParadgmaControll to receive requests.

## Project goal

ParadgmaControll aims to turn computers into execution environments controlled by artificial intelligence.

The idea is to let users delegate tasks, coordinate specialized agents and follow operations directly from the smartphone, without having to physically interact with the computer.

More than a remote terminal or an automation tool, the goal is to build a smart computer management platform.

**Install it on the PC. Connect from the smartphone. Send commands. ParadgmaControll plans and executes.**

---

## License

Open source project.

See the licensing information available in this repository.
