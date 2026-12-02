/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Text.Json;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using OpenSource1.Infrastructure.Bootstrap;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Infrastructure.Identity;
using OpenSource1.Application.Services;

namespace OpenSource1.Bootstrap;

internal static class BootstrapProgram
{
    public static async Task<int> Main(string[] args)
    {
        BootstrapReport report;
        if (args.Length != 2)
            report = new(false, [new("request", "failed", Cause: "usage_migrate_seed_verify_base_demo_test")]);
        else
        {
            var builder = Host.CreateApplicationBuilder(new HostApplicationBuilderSettings
            {
                Args = [], EnvironmentName = "Production", ContentRootPath = AppContext.BaseDirectory
            });
            // Stdout is a single sanitized report. Never emit connection strings or Identity diagnostics here.
            builder.Logging.ClearProviders();
            builder.Services.AddHttpContextAccessor();
            builder.Services.AddApplicationData(builder.Configuration);
            builder.Services.AddApplicationIdentity(builder.Configuration);
            builder.Services.AddApplicationServices();
            builder.Services.AddSingleton<DatabaseProvisioner>();
            builder.Services.AddSingleton<BootstrapRunner>();
            using var host = builder.Build();
            using var deadline = new CancellationTokenSource(TimeSpan.FromMinutes(5));
            report = await host.Services.GetRequiredService<BootstrapRunner>().RunAsync(new(args[0], args[1]), deadline.Token);
        }
        Console.WriteLine(JsonSerializer.Serialize(report, new JsonSerializerOptions(JsonSerializerDefaults.Web)));
        return report.Success ? 0 : 1;
    }
}
