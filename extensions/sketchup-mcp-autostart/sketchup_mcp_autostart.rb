# frozen_string_literal: true

require 'sketchup'
require 'extensions'

module LocalSketchUpMcpAutoStart
  unless file_loaded?(__FILE__)
    extension = SketchupExtension.new('SketchUp MCP Auto Start', 'sketchup_mcp_autostart/main')
    extension.description = '启动 SketchUp 时，仅在本机 127.0.0.1:9876 启动已启用的 MCP 服务。手动停止后，本次会话不再自动启动。'
    extension.version = '1.0.0'
    extension.creator = 'Local'
    Sketchup.register_extension(extension, true)
    file_loaded(__FILE__)
  end
end
