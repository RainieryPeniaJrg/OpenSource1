/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Text.Json;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Npgsql;
using OpenSource1.Api.Infrastructure;
using OpenSource1.Application.Features.Notificaciones;
using OpenSource1.AmpliacionTests.TestInfrastructure;

namespace OpenSource1.AmpliacionTests;

[Collection(AmpliacionCollection.Name)]
public sealed class NotificacionesErrorSanitizationTests
{
    // Entirely synthetic: never use a real connection string or database diagnostic here.
    private const string Diagnostic = "T1_R1_SYNTHETIC_STORE_DIAGNOSTIC";

    [Theory]
    [InlineData("Development", "Feed")]
    [InlineData("Development", "Summary")]
    [InlineData("Development", "SingleRead")]
    [InlineData("Development", "BulkRead")]
    [InlineData("Production", "Feed")]
    [InlineData("Production", "Summary")]
    [InlineData("Production", "SingleRead")]
    [InlineData("Production", "BulkRead")]
    public async Task AuthorizedStoreFailureIsSafe500InBothEnvironments(string environment, string operation)
    {
        var store = new FailingStore();
        using var factory = new ApiFactory
        {
            EnvironmentName = environment,
            Configure = services =>
            {
                services.RemoveAll<INotificacionesLecturas>();
                services.AddSingleton<INotificacionesLecturas>(store);
            }
        };
        using var client = factory.Client();
        Assert.Equal(environment, factory.Services.GetRequiredService<IHostEnvironment>().EnvironmentName);
        var (method, path) = operation switch
        {
            "Feed" => (HttpMethod.Get, "/api/notificaciones"),
            "Summary" => (HttpMethod.Get, "/api/notificaciones/resumen"),
            "SingleRead" => (HttpMethod.Post, "/api/notificaciones/11111111-1111-1111-1111-111111111111/leida"),
            "BulkRead" => (HttpMethod.Post, "/api/notificaciones/leidas"),
            _ => throw new ArgumentOutOfRangeException(nameof(operation))
        };

        using var request = new HttpRequestMessage(method, path);
        using var response = await client.SendAsync(request);
        var body = await response.Content.ReadAsStringAsync();

        Assert.Equal(1, factory.IdentityCalls);
        Assert.Equal((operation, "reader/string-A"), Assert.Single(store.Calls));
        Assert.Equal(HttpStatusCode.InternalServerError, response.StatusCode);
        Assert.False(response.IsSuccessStatusCode);
        Assert.True(response.Headers.CacheControl?.NoStore);
        Assert.Equal("application/problem+json", response.Content.Headers.ContentType?.MediaType);
        Assert.DoesNotContain(Diagnostic, body);
        using var problem = JsonDocument.Parse(body);
        Assert.Equal(500, problem.RootElement.GetProperty("status").GetInt32());
        Assert.True(!problem.RootElement.TryGetProperty("detail", out var detail) || detail.ValueKind == JsonValueKind.Null);
    }

    [Fact]
    public void ExistingFactoryCallersStillDefaultToProduction()
    {
        using var factory = new ApiFactory();
        using var client = factory.Client();
        Assert.Equal(Environments.Production, factory.Services.GetRequiredService<IHostEnvironment>().EnvironmentName);
    }

    [Theory]
    [InlineData("Development", "/api/notificaciones", false)]
    [InlineData("Development", "/api/notificaciones/", false)]
    [InlineData("Development", "/API/NOTIFICACIONES/resumen", false)]
    [InlineData("Development", "/api/notificaciones-extra", true)]
    [InlineData("Development", "/api/notificaciones2/resumen", true)]
    [InlineData("Development", "/api/notificaciones.extra", true)]
    [InlineData("Development", "/api/productos", true)]
    [InlineData("Development", "/api/ventas", false)]
    [InlineData("Development", "/api/integracion/eventos", false)]
    [InlineData("Production", "/api/notificaciones-extra", false)]
    [InlineData("Production", "/api/productos", false)]
    public async Task GenericErrorDetailPreservesSegmentAndLegacyContracts(string environment, string path, bool exposesDetail)
    {
        using var services = new ServiceCollection().AddLogging().AddProblemDetails().BuildServiceProvider();
        var host = new Mock<IHostEnvironment>();
        host.SetupGet(x => x.EnvironmentName).Returns(environment);
        var handler = new GlobalExceptionHandler(services.GetRequiredService<IProblemDetailsService>(), host.Object,
            NullLogger<GlobalExceptionHandler>.Instance);
        await using var body = new MemoryStream();
        var context = new DefaultHttpContext();
        context.Request.Path = path;
        context.Response.Body = body;

        Assert.True(await handler.TryHandleAsync(context, new NpgsqlException(Diagnostic), CancellationToken.None));
        Assert.Equal(500, context.Response.StatusCode);
        body.Position = 0;
        using var problem = await JsonDocument.ParseAsync(body);
        Assert.Equal(500, problem.RootElement.GetProperty("status").GetInt32());
        Assert.True(problem.RootElement.TryGetProperty("traceId", out _));
        if (exposesDetail)
            Assert.Equal(Diagnostic, problem.RootElement.GetProperty("detail").GetString());
        else
            Assert.True(!problem.RootElement.TryGetProperty("detail", out var detail) || detail.ValueKind == JsonValueKind.Null);
    }

    // Replace only the persistence port. JWT validation, access gate, controller,
    // exception middleware and ProblemDetails serialization are the application's real pipeline.
    private sealed class FailingStore : INotificacionesLecturas
    {
        public List<(string Operation, string Reader)> Calls { get; } = [];
        private NpgsqlException Failure(string operation, string reader)
        {
            Calls.Add((operation, reader));
            return new NpgsqlException(Diagnostic);
        }
        public Task<NotificacionesPagina> ConsultarAsync(string userId, NotificacionesFiltro filtro, CancellationToken ct)
            => Task.FromException<NotificacionesPagina>(Failure("Feed", userId));
        public Task<NotificacionesResumen> ResumenAsync(string userId, CancellationToken ct)
            => Task.FromException<NotificacionesResumen>(Failure("Summary", userId));
        public Task<LecturaResultado> MarcarAsync(string userId, Guid eventId, CancellationToken ct)
            => Task.FromException<LecturaResultado>(Failure("SingleRead", userId));
        public Task MarcarTodasAsync(string userId, CancellationToken ct)
            => Task.FromException(Failure("BulkRead", userId));
    }
}
