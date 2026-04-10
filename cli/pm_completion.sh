#!/bin/bash
# pm_completion.sh - biomedical-iot-pm CLI 自动补全脚本
# 支持 bash 和 zsh
#
# 安装方法:
#   Bash: 将此文件复制到 /etc/bash_completion.d/ 或 source pm_completion.sh
#   Zsh:  将此文件复制到 ~/.zsh/completion/ 并在 .zshrc 中添加对应路径

_pm_complete() {
    local cur prev words cword
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"

    # 主命令
    local commands="device alert recommendation diagnose"

    # 全局选项
    local global_opts="--host --mock --output --python --help --version"

    # 子命令
    local device_subcmds="list status features"
    local alert_subcmds="list detail count"
    local recommendation_subcmds="list export"
    local diagnose_subcmds=""

    # 选项
    local format_opts="table json text"
    local severity_opts="critical warning info"
    local period_opts="daily weekly monthly"

    # 当前命令上下文
    local cmd=""
    local subcmd=""

    for ((i=1; i<COMP_CWORD; i++)); do
        local w="${COMP_WORDS[i]}"
        case "$w" in
            device)
                cmd="device"
                ;;
            alert)
                cmd="alert"
                ;;
            recommendation)
                cmd="recommendation"
                ;;
            diagnose)
                cmd="diagnose"
                ;;
            list|status|features|detail|count|export)
                subcmd="$w"
                ;;
        esac
    done

    # 根据上下文提供补全
    case "${cmd}" in
        "")
            # 主命令级别
            case "${cur}" in
                -*)
                    COMPREPLY=($(compgen -W "${global_opts}" -- "${cur}"))
                    ;;
                *)
                    COMPREPLY=($(compgen -W "${commands}" -- "${cur}"))
                    ;;
            esac
            ;;
        device)
            case "${subcmd}" in
                "")
                    case "${cur}" in
                        -*)
                            COMPREPLY=($(compgen -W "-f --format" -- "${cur}"))
                            ;;
                        *)
                            COMPREPLY=($(compgen -W "${device_subcmds}" -- "${cur}"))
                            ;;
                    esac
                    ;;
                list|features)
                    case "${cur}" in
                        -*)
                            COMPREPLY=($(compgen -W "-f --format" -- "${cur}"))
                            ;;
                        *)
                            # 设备 ID 补全（需要 API 支持）
                            ;;
                    esac
                    ;;
                status)
                    case "${cur}" in
                        -*)
                            COMPREPLY=($(compgen -W "-f --format" -- "${cur}"))
                            ;;
                        *)
                            # 设备 ID 补全
                            ;;
                    esac
                    ;;
            esac
            ;;
        alert)
            case "${subcmd}" in
                "")
                    case "${cur}" in
                        -*)
                            COMPREPLY=($(compgen -W "--severity --hours" -- "${cur}"))
                            ;;
                        *)
                            COMPREPLY=($(compgen -W "${alert_subcmds}" -- "${cur}"))
                            ;;
                    esac
                    ;;
                list)
                    case "${cur}" in
                        -*)
                            COMPREPLY=($(compgen -W "--severity --hours -f --format" -- "${cur}"))
                            ;;
                        *)
                            COMPREPLY=($(compgen -W "${severity_opts}" -- "${cur}"))
                            ;;
                    esac
                    ;;
                detail)
                    # 告警 ID 补全
                    ;;
                count)
                    case "${cur}" in
                        -*)
                            COMPREPLY=($(compgen -W "--today --severity" -- "${cur}"))
                            ;;
                        *)
                            COMPREPLY=($(compgen -W "${severity_opts}" -- "${cur}"))
                            ;;
                    esac
                    ;;
            esac
            ;;
        recommendation)
            case "${subcmd}" in
                "")
                    case "${cur}" in
                        -*)
                            COMPREPLY=($(compgen -W "--top --format" -- "${cur}"))
                            ;;
                        *)
                            COMPREPLY=($(compgen -W "${recommendation_subcmds}" -- "${cur}"))
                            ;;
                    esac
                    ;;
                list)
                    case "${cur}" in
                        -*)
                            COMPREPLY=($(compgen -W "--top --format" -- "${cur}"))
                            ;;
                    esac
                    ;;
                export)
                    case "${cur}" in
                        -*)
                            COMPREPLY=($(compgen -W "--filepath --format" -- "${cur}"))
                            ;;
                        *)
                            compopt -o filenames
                            COMPREPLY=($(compgen -f -- "${cur}"))
                            ;;
                    esac
                    ;;
            esac
            ;;
        diagnose)
            case "${cur}" in
                -*)
                    COMPREPLY=($(compgen -W "-f --format" -- "${cur}"))
                    ;;
                *)
                    # 设备 ID 补全
                    ;;
            esac
            ;;
    esac

    return 0
}

# 注册补全函数
complete -F _pm_complete pm
complete -F _pm_complete pm-python

# Zsh 补全支持（可选）
if [[ -n "${ZSH_VERSION}" ]]; then
    # zsh 补全函数
    _pm_zsh_complete() {
        local -a commands
        commands=(
            'device:设备状态查询'
            'alert:告警管理'
            'recommendation:维护建议'
            'diagnose:设备诊断'
        )

        local -a device_subcmds
        device_subcmds=(
            'list:列出所有设备'
            'status:查询设备详情'
            'features:查询设备特征'
        )

        local -a alert_subcmds
        alert_subcmds=(
            'list:列出告警'
            'detail:告警详情'
            'count:告警统计'
        )

        local -a recommendation_subcmds
        recommendation_subcmds=(
            'list:维护建议列表'
            'export:导出建议'
        )

        _describe 'command' commands
        _describe 'device_subcommand' device_subcmds
        _describe 'alert_subcommand' alert_subcmds
        _describe 'recommendation_subcommand' recommendation_subcmds
    }

    compdef _pm_zsh_complete pm
fi
