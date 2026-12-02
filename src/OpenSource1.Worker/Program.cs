/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using OpenSource1.Application.Integration;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Infrastructure.Integration;

namespace OpenSource1.Worker;

public static class Program
{
    public static async Task<int> Main(string[] args)
    {
        var builder = Host.CreateApplicationBuilder(new HostApplicationBuilderSettings
        {
            Args = [], EnvironmentName = "Production", ContentRootPath = AppContext.BaseDirectory
        });
        var role = builder.Configuration["Worker:Role"] ?? "all";
        if (role is not ("relay" or "consumer" or "all"))
        {
            Console.Error.WriteLine("worker_role_invalid");
            return 2;
        }
        builder.Logging.ClearProviders(); builder.Logging.AddSimpleConsole();
        builder.Services.AddApplicationData(builder.Configuration);
        builder.Services.Configure<HostOptions>(o => o.ShutdownTimeout = TimeSpan.FromSeconds(20));
        builder.Services.AddHostedService<WorkerHost>();
        using var host = builder.Build();
        await host.RunAsync();
        return 0;
    }
}

internal sealed class WorkerHost(IServiceScopeFactory scopes, Microsoft.Extensions.Configuration.IConfiguration config,
    ILogger<WorkerHost> logger) : BackgroundService
{
    protected override Task ExecuteAsync(CancellationToken ct)
    {
        var role = config["Worker:Role"] ?? "all";
        var jobs = new List<Task>();
        if (role is "relay" or "all") jobs.Add(Loop(false, ct));
        if (role is "consumer" or "all") jobs.Add(Loop(true, ct));
        return Task.WhenAll(jobs);
    }

    private async Task Loop(bool consumer, CancellationToken ct)
    {
        while (!ct.IsCancellationRequested)
        {
            try
            {
                await RabbitMqTopology.EnsureAsync(config, ct);
                if (consumer)
                {
                    await using var scope = scopes.CreateAsyncScope();
                    await scope.ServiceProvider.GetRequiredService<IVentaEventConsumer>().RunAsync(ct);
                }
                else
                {
                    while (!ct.IsCancellationRequested)
                    {
                        await using var scope = scopes.CreateAsyncScope();
                        var count = await scope.ServiceProvider.GetRequiredService<IOutboxRelay>().DispatchOnceAsync(ct);
                        await Task.Delay(count == 0 ? 1000 : 100, ct);
                    }
                }
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested) { break; }
            catch (Exception)
            {
                logger.LogWarning("{Code}", consumer ? "consumer_unavailable_retrying" : "relay_unavailable_retrying");
                await Task.Delay(TimeSpan.FromSeconds(5), ct);
            }
        }
    }
}
