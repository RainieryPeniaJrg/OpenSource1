/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.Extensions.Configuration;
using RabbitMQ.Client;

namespace OpenSource1.Infrastructure.Integration;

public sealed class RabbitMqOptions
{
    public string Host { get; set; } = "";
    public int Port { get; set; } = 5672;
    public string VirtualHost { get; set; } = "";
    public string Username { get; set; } = "";
    public string Password { get; set; } = "";

    public static RabbitMqOptions Read(IConfiguration config) => config.GetSection("RabbitMq").Get<RabbitMqOptions>() ?? new();

    public ConnectionFactory Factory()
    {
        if (string.IsNullOrWhiteSpace(Host) || Port is < 1 or > 65535 || string.IsNullOrWhiteSpace(VirtualHost)
            || string.IsNullOrWhiteSpace(Username) || Username.Equals("guest", StringComparison.OrdinalIgnoreCase)
            || Password.Length < 24)
            throw new InvalidOperationException("messaging_configuration_invalid");
        return new ConnectionFactory
        {
            HostName = Host, Port = Port, VirtualHost = VirtualHost, UserName = Username, Password = Password,
            AutomaticRecoveryEnabled = false, RequestedConnectionTimeout = TimeSpan.FromSeconds(3),
            ContinuationTimeout = TimeSpan.FromSeconds(5), RequestedHeartbeat = TimeSpan.FromSeconds(10),
            // Admit the broker's bounded transport envelope so the consumer can
            // durably quarantine >64KiB contract violations instead of closing
            // the connection before its handler and stranding later deliveries.
            MaxInboundMessageBodySize = 1048576
        };
    }
}
