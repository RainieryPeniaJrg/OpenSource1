/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Npgsql;
using OpenSource1.Application.Services;
using OpenSource1.Bootstrap;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Infrastructure.Identity;
using OpenSource1.Infrastructure.Bootstrap;
using OpenSource1.Core.Entities.Inventario;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Seeding;

[Collection(Parte3Collection.Name)]
public sealed class SeedTests(Parte3Fixture fixture)
{
    private const string Password = "SyntheticSeedOnly_2026Z";
    private ServiceProvider Services(string? password = Password, TimeProvider? clock = null)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["ConnectionStrings:DefaultConnection"] = fixture.Connection("seedapp_" + Guid.NewGuid().ToString("N")),
            ["ConnectionStrings:IdentityConnection"] = fixture.Connection("seedid_" + Guid.NewGuid().ToString("N")),
            ["Jwt:SigningKey"] = "SyntheticSeedFixture_NotAProductionSecret_2026",
            ["UserSeed:Enabled"] = "true", ["UserSeed:DefaultPassword"] = password
        }).Build();
        var services = new ServiceCollection();
        services.AddSingleton<IConfiguration>(config);
        services.AddLogging();
        services.AddHttpContextAccessor();
        services.AddApplicationData(config);
        services.AddApplicationIdentity(config);
        services.AddApplicationServices();
        services.AddDataProtection().UseEphemeralDataProtectionProvider();
        services.AddSingleton<BootstrapRunner>();
        if (clock is not null) services.AddSingleton(clock);
        return services.BuildServiceProvider();
    }

    private static async Task<BootstrapReport> Run(ServiceProvider services, string mode = "seed", string profile = "demo")
    {
        var report = await services.GetRequiredService<BootstrapRunner>().RunAsync(new(mode, profile), CancellationToken.None);
        Assert.True(report.Success, System.Text.Json.JsonSerializer.Serialize(report));
        return report;
    }

    [Fact]
    public async Task SeedDosVeces_NoDuplicaStockSeriesNiUsuarios_YConservaEdicionesYPasswordExistente()
    {
        await using var services = Services();
        await Run(services, "migrate");
        await Run(services);
        await using var first = services.CreateAsyncScope();
        var db = first.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        var product = await db.Productos.SingleAsync(p => p.Codigo == "AX-DEMO-01");
        var client = await db.SociosNegocio.SingleAsync(p => p.Email == "cliente@demo.axion.invalid");
        Assert.NotNull(client.GrupoClienteContableId);
        Assert.NotNull(product.GrupoInventarioId);
        Assert.Equal(100m, await db.MovimientosProducto.Where(p => p.ProductoId == product.Id).SumAsync(p => p.Cantidad));
        var snapshot = await Counts(db);
        product.Nombre = "Owner edited name";
        await db.SaveChangesAsync();
        var users = first.ServiceProvider.GetRequiredService<UserManager<Usuario>>();
        var admin = (await users.FindByNameAsync("admin"))!;
        Assert.True((await users.ChangePasswordAsync(admin, Password, "OwnerChanged_2026Z")).Succeeded);
        var passwordHash = admin.PasswordHash;
        var usersCount = await users.Users.CountAsync();
        await Run(services);
        await using var second = services.CreateAsyncScope();
        var secondDb = second.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        Assert.Equal(snapshot, await Counts(secondDb));
        Assert.Equal("Owner edited name", (await secondDb.Productos.SingleAsync(p => p.Id == product.Id)).Nombre);
        var secondUsers = second.ServiceProvider.GetRequiredService<UserManager<Usuario>>();
        Assert.Equal(passwordHash, (await secondUsers.FindByNameAsync("admin"))!.PasswordHash);
        Assert.Equal(usersCount, await secondUsers.Users.CountAsync());
        await Run(services, "verify");
    }

    [Fact]
    public async Task SeedConcurrente_ReconciliaSinNuevaEntrada()
    {
        await using var services = Services();
        await Run(services, "migrate");
        await Task.WhenAll(Run(services), Run(services));
        await using var scope = services.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        Assert.Equal(1, await db.RegistrosDiario.CountAsync());
        Assert.Equal(1, await db.MovimientosProducto.CountAsync());
        Assert.Equal(100m, await db.MovimientosProducto.SumAsync(p => p.Cantidad));
    }

    [Fact]
    public async Task FalloTrasCommitDeDiario_ReconciliaSinNuevaEntrada()
    {
        await using var services = Services();
        await Run(services, "migrate");
        await using var scope = services.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        await db.Database.ExecuteSqlRawAsync("""
            CREATE FUNCTION lab_fail_stock_mark() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN IF NEW."OperationId" = 'demo-stock' AND NEW."Status" = 'complete' THEN
                RAISE EXCEPTION 'Lab-only interrupted journal'; END IF; RETURN NEW; END $$;
            CREATE TRIGGER lab_fail_mark BEFORE INSERT OR UPDATE ON "BootstrapSeedOperations"
            FOR EACH ROW EXECUTE FUNCTION lab_fail_stock_mark();
            """);
        var failed = await services.GetRequiredService<BootstrapRunner>().RunAsync(new("seed", "demo"), CancellationToken.None);
        Assert.False(failed.Success);
        Assert.Equal(1, await db.RegistrosDiario.CountAsync());
        await db.Database.ExecuteSqlRawAsync("DROP TRIGGER lab_fail_mark ON \"BootstrapSeedOperations\"; DROP FUNCTION lab_fail_stock_mark()");
        await Run(services);
        Assert.Equal(1, await db.RegistrosDiario.CountAsync());
        Assert.Equal(100m, await db.MovimientosProducto.SumAsync(p => p.Cantidad));
    }

    [Fact]
    public async Task SeedBase_RolesYAdministrador_SinCrearDemo_YReparaCatalogoAusente()
    {
        await using var services = Services();
        await Run(services, "migrate", "base");
        await using var scope = services.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        await db.Database.ExecuteSqlRawAsync("DELETE FROM \"UnidadesMedida\" WHERE \"Codigo\"='KG'");
        await Run(services, profile: "base");
        Assert.True(await db.UnidadesMedida.AnyAsync(p => p.Codigo == "KG"));
        Assert.Empty(await db.Productos.ToListAsync());
        var identity = scope.ServiceProvider.GetRequiredService<AppIdentityDbContext>();
        Assert.Equal(1, await identity.Users.CountAsync());
        Assert.Equal(4, await identity.Roles.CountAsync());
        await Run(services, "verify", "base");
    }

    private static async Task<string> Counts(ApplicationDbContext db) => string.Join(',',
        await db.Series.CountAsync(), await db.LineasSerie.CountAsync(), await db.SociosNegocio.CountAsync(),
        await db.Productos.CountAsync(), await db.RegistrosDiario.CountAsync(),
        await db.MovimientosProducto.CountAsync(), await db.MovimientosValor.CountAsync(),
        await db.MovimientosProducto.SumAsync(p => p.Cantidad), await db.MovimientosValor.SumAsync(p => p.ImporteCosto));

    [Theory]
    [InlineData(null)]
    [InlineData("weak")]
    public async Task ConfiguracionPrivadaInvalida_NoModificaCatalogoNiUsuarios(string? password)
    {
        await using var services = Services(password);
        await Run(services, "migrate", "base");
        await using var scope = services.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        await db.Database.ExecuteSqlRawAsync("DELETE FROM \"UnidadesMedida\" WHERE \"Codigo\"='KG'");
        var report = await services.GetRequiredService<BootstrapRunner>().RunAsync(new("seed", "base"), CancellationToken.None);
        Assert.False(report.Success);
        Assert.False(await db.UnidadesMedida.AnyAsync(p => p.Codigo == "KG"));
        Assert.Equal(0, await scope.ServiceProvider.GetRequiredService<AppIdentityDbContext>().Users.CountAsync());
    }

    [Fact]
    public async Task FechaCambioDeMes_AseguraSerieDemoVigenteSinReescribirDocumento()
    {
        var clock = new MutableClock(new DateTimeOffset(2026, 10, 31, 23, 59, 0, TimeSpan.Zero));
        await using var services = Services(clock: clock);
        await Run(services, "migrate");
        await Run(services);
        await using var scope = services.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
        var before = await Counts(db);
        var movement = await db.MovimientosProducto.SingleAsync();
        Assert.Equal(new DateOnly(2026, 10, 31), movement.FechaRegistro);
        clock.Now = clock.Now.AddDays(1);
        await Run(services);
        Assert.Equal(before, await Counts(db));
        await db.Entry(movement).ReloadAsync();
        Assert.Equal(new DateOnly(2026, 10, 31), movement.FechaRegistro);
        await using var numbering = services.CreateAsyncScope();
        var next = await numbering.ServiceProvider.GetRequiredService<OpenSource1.Application.Data.IGeneradorNumeroDocumento>()
            .ProximoNumeroAsync(SerieDiarioInventarioIds.SerieId, new DateOnly(2026, 11, 1));
        Assert.True(next.EsExito);
    }

    private sealed class MutableClock(DateTimeOffset now) : TimeProvider
    {
        public DateTimeOffset Now { get; set; } = now;
        public override DateTimeOffset GetUtcNow() => Now;
    }

    [Fact]
    public async Task VerificarDemo_SinDemoFallaYSinMutar()
    {
        await using var services = Services();
        await Run(services, "migrate", "base");
        await Run(services, profile: "base");
        var report = await services.GetRequiredService<BootstrapRunner>().RunAsync(new("verify", "demo"), CancellationToken.None);
        Assert.False(report.Success);
        await using var scope = services.CreateAsyncScope();
        Assert.Equal(0, await scope.ServiceProvider.GetRequiredService<ApplicationDbContext>().Productos.CountAsync());
        await Run(services, "verify", "base");
    }
}
