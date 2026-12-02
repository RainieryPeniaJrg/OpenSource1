/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.DataProtection;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Npgsql;
using OpenSource1.Application.Security;
using OpenSource1.Bootstrap;
using OpenSource1.Infrastructure.Bootstrap;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Infrastructure.Identity;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Bootstrap;

[Collection(Parte3Collection.Name)]
public sealed class BootstrapReadinessTests(Parte3Fixture fixture)
{
    [Fact]
    public async Task Readiness_ExigeSeedVerificado_YLaConsultaNoModificaElJournal()
    {
        var app = "ready_" + Guid.NewGuid().ToString("N");
        var identity = "readyid_" + Guid.NewGuid().ToString("N");
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["ConnectionStrings:DefaultConnection"] = fixture.Connection(app),
            ["ConnectionStrings:IdentityConnection"] = fixture.Connection(identity),
            ["Jwt:SigningKey"] = "SyntheticReadinessFixture_NotAProductionSecret_2026"
        }).Build();
        var services = new ServiceCollection();
        services.AddSingleton<IConfiguration>(config);
        services.AddLogging();
        services.AddHttpContextAccessor();
        services.AddApplicationData(config);
        services.AddApplicationIdentity(config);
        services.AddSingleton<BootstrapRunner>();
        var scratch = Environment.GetEnvironmentVariable("AXION_SCRATCH")!;
        var keyDirectory = Directory.CreateDirectory(Path.Combine(scratch, "readiness-keys-" + Guid.NewGuid().ToString("N")));
        if (!OperatingSystem.IsWindows()) File.SetUnixFileMode(keyDirectory.FullName,
            UnixFileMode.UserRead | UnixFileMode.UserWrite | UnixFileMode.UserExecute);
        services.AddDataProtection().PersistKeysToFileSystem(keyDirectory);
        await using var provider = services.BuildServiceProvider();
        var report = await provider.GetRequiredService<BootstrapRunner>().RunAsync(new("migrate", "base"), CancellationToken.None);
        Assert.True(report.Success, string.Join(';', report.Stages));
        var readiness = provider.GetRequiredService<BootstrapReadinessCheck>();
        var missingUsers = await readiness.CheckHealthAsync(new HealthCheckContext());
        Assert.Equal(HealthStatus.Unhealthy, missingUsers.Status);
        Assert.Equal("base_data_missing", missingUsers.Description);
        // Controlled lab data via the real Identity seeder; this is not proof of the future T03 coordinator.
        var seed = new IdentitySeedHostedService(provider.GetRequiredService<IServiceScopeFactory>(),
            Options.Create(new UserSeedOptions { Enabled = true, DefaultPassword = "SyntheticOnly_2026Z" }),
            NullLogger<IdentitySeedHostedService>.Instance);
        await seed.StartAsync(CancellationToken.None);
        var missingVerification = await readiness.CheckHealthAsync(new HealthCheckContext());
        Assert.Equal(HealthStatus.Unhealthy, missingVerification.Status);
        Assert.Equal("bootstrap_not_verified", missingVerification.Description);
        await using var connection = new NpgsqlConnection(fixture.Connection(app));
        await connection.OpenAsync();
        await using (var journal = new NpgsqlCommand("""
            INSERT INTO "BootstrapSeedOperations"("Profile","Version","OperationId","Status","UpdatedAtUtc")
            VALUES ('base',1,'verified','complete','2026-01-01T00:00:00Z')
            """, connection))
            await journal.ExecuteNonQueryAsync();
        Assert.Equal(HealthStatus.Healthy, (await readiness.CheckHealthAsync(new HealthCheckContext())).Status);
        Assert.Equal(HealthStatus.Healthy, (await readiness.CheckHealthAsync(new HealthCheckContext())).Status);
        await using var unchanged = new NpgsqlCommand("""
            SELECT count(*) FROM "BootstrapSeedOperations" WHERE "Profile"='base' AND "Version"=1
            AND "OperationId"='verified' AND "Status"='complete' AND "UpdatedAtUtc"='2026-01-01T00:00:00Z'
            """, connection);
        Assert.Equal(1L, await unchanged.ExecuteScalarAsync());
        config["ConnectionStrings:DefaultConnection"] = new NpgsqlConnectionStringBuilder(fixture.Connection(app))
            { Host = "127.0.0.1,/tmp" }.ConnectionString;
        config["ConnectionStrings:IdentityConnection"] = new NpgsqlConnectionStringBuilder(fixture.Connection(identity))
            { Host = "127.0.0.1,/tmp" }.ConnectionString;
        Assert.Equal(HealthStatus.Unhealthy, (await readiness.CheckHealthAsync(new HealthCheckContext())).Status);
    }
}
