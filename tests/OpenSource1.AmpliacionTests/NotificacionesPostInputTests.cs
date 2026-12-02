/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using OpenSource1.AmpliacionTests.TestInfrastructure;

namespace OpenSource1.AmpliacionTests;

[Collection(AmpliacionCollection.Name)]
public sealed class NotificacionesPostInputTests
{
    public static IEnumerable<object[]> InvalidBodies()
    {
        foreach (var environment in new[] { "Development", "Testing", "Production" })
        foreach (var operation in new[] { "all", "one" })
        foreach (var kind in new[] { "json", "plain", "no-content-type", "malformed-multipart", "missing-boundary" })
            yield return new object[] { environment, operation, kind };
    }

    public static IEnumerable<object[]> EnvironmentsAndOperations()
    {
        foreach (var environment in new[] { "Development", "Testing", "Production" })
        foreach (var operation in new[] { "all", "one" })
            yield return new object[] { environment, operation };
    }

    [Theory, MemberData(nameof(InvalidBodies))]
    public async Task ValidHeaderCsrfInvalidBodyIsSafe400WithoutApi(string environment, string operation, string kind)
    {
        using var f = new BlazorFactory();
        using var host = f.WithWebHostBuilder(b => b.UseEnvironment(environment));
        Assert.Equal(environment, host.Services.GetRequiredService<IHostEnvironment>().EnvironmentName);
        using var c = host.CreateClient(new() { AllowAutoRedirect = false, BaseAddress = new Uri("https://localhost") });
        await SignIn(c);
        var token = await Token(c);
        var before = f.Calls;
        using var request = new HttpRequestMessage(HttpMethod.Post, Route(operation));
        request.Headers.Add("RequestVerificationToken", token);
        request.Content = Body(kind);
        using var response = await c.SendAsync(request);
        await Safe400(response);
        Assert.Equal(before, f.Calls); // Includes any status-page reexecution's summary read.
    }

    [Theory, MemberData(nameof(EnvironmentsAndOperations))]
    public async Task OrdinaryFormIs303WithOneCorrectApiCall(string environment, string operation)
    {
        using var f = new BlazorFactory();
        using var host = f.WithWebHostBuilder(b => b.UseEnvironment(environment));
        Assert.Equal(environment, host.Services.GetRequiredService<IHostEnvironment>().EnvironmentName);
        using var c = host.CreateClient(new() { AllowAutoRedirect = false, BaseAddress = new Uri("https://localhost") });
        await SignIn(c);
        var token = await Token(c);
        var before = f.Requests.Count;
        using var response = await c.PostAsync(Route(operation), new FormUrlEncodedContent(new Dictionary<string, string>
        { ["__RequestVerificationToken"] = token, ["pagina"] = "2", ["soloNoLeidas"] = "true" }));
        Assert.Equal(303, (int)response.StatusCode);
        Assert.True(response.Headers.CacheControl?.NoStore);
        Assert.Equal("/notificaciones?pagina=2&soloNoLeidas=true&estado=leida", response.Headers.Location?.OriginalString);
        var call = Assert.Single(f.Requests.Skip(before));
        Assert.Equal("POST", call.Method);
        Assert.True(call.Bearer);
        Assert.Equal("/api" + Route(operation), call.Uri);
    }

    [Theory, MemberData(nameof(EnvironmentsAndOperations))]
    public async Task MissingAndIncorrectHeaderCsrfRejectBeforeApi(string environment, string operation)
    {
        using var f = new BlazorFactory();
        using var host = f.WithWebHostBuilder(b => b.UseEnvironment(environment));
        Assert.Equal(environment, host.Services.GetRequiredService<IHostEnvironment>().EnvironmentName);
        using var c = host.CreateClient(new() { AllowAutoRedirect = false, BaseAddress = new Uri("https://localhost") });
        await SignIn(c);
        _ = await Token(c);
        var before = f.Calls;
        foreach (var invalid in new[] { false, true })
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, Route(operation)) { Content = Body("json") };
            if (invalid) request.Headers.Add("RequestVerificationToken", "incorrect-unit-input");
            using var response = await c.SendAsync(request);
            await Safe400(response);
            Assert.Equal(before, f.Calls);
        }
    }

    [Theory, InlineData("all"), InlineData("one")]
    public async Task CallerCancellationStillReachesPostUpstream(string operation)
    {
        using var f = new BlazorFactory();
        using var c = await f.Signed();
        Assert.Equal("Testing", f.Services.GetRequiredService<IHostEnvironment>().EnvironmentName);
        var token = await Token(c);
        var started = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var cancelled = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        f.Reply = async (_, ct) =>
        {
            started.SetResult();
            try { await Task.Delay(Timeout.Infinite, ct); }
            catch (OperationCanceledException) { cancelled.SetResult(); throw; }
            return new HttpResponseMessage(HttpStatusCode.NoContent);
        };
        using var abort = new CancellationTokenSource();
        var pending = c.PostAsync(Route(operation), new FormUrlEncodedContent(new Dictionary<string, string>
        { ["__RequestVerificationToken"] = token }), abort.Token);
        await started.Task.WaitAsync(TimeSpan.FromSeconds(5));
        abort.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => pending);
        await cancelled.Task.WaitAsync(TimeSpan.FromSeconds(5));
    }

    private static string Route(string operation) => operation == "all" ? "/notificaciones/leidas" : $"/notificaciones/{BlazorFactory.Event}/leida";
    private static async Task SignIn(HttpClient c)
    {
        using var r = await c.GetAsync("/__t2/session?role=Administrador");
        Assert.Equal(204, (int)r.StatusCode);
    }
    private static async Task<string> Token(HttpClient c)
    {
        using var r = await c.GetAsync("/account/login");
        Assert.Equal(200, (int)r.StatusCode);
        var match = Regex.Match(await r.Content.ReadAsStringAsync(), "name=\"__RequestVerificationToken\"[^>]*value=\"([^\"]+)\"");
        Assert.True(match.Success, "Existing login form supplies a real antiforgery token");
        return WebUtility.HtmlDecode(match.Groups[1].Value);
    }
    [Theory, InlineData("malformed-multipart"), InlineData("missing-boundary")]
    public async Task MalformedBodiesReachRealFormReaderRejections(string kind)
    {
        using var body = Body(kind);
        var http = new DefaultHttpContext();
        http.Request.ContentType = body.Headers.ContentType?.ToString();
        http.Request.Body = await body.ReadAsStreamAsync();
        var error = await Record.ExceptionAsync(() => http.Request.ReadFormAsync());
        // Assert types only; parser diagnostic messages must not enter test reports.
        if (kind == "missing-boundary") Assert.IsType<InvalidDataException>(error);
        else Assert.IsType<IOException>(error);
    }

    private static HttpContent Body(string kind)
    {
        if (kind == "missing-boundary") return new StringContent("{}", Encoding.UTF8, "multipart/form-data");
        if (kind == "no-content-type") return new ByteArrayContent(Encoding.UTF8.GetBytes("{}"));
        if (kind == "malformed-multipart")
        {
            // Real parser rejection, no replacement feature and no relaxed body limits.
            var body = new StringContent("--owned-boundary\r\nContent-Disposition: form-data; name=\"pagina\"\r\n\r\n2", Encoding.UTF8);
            body.Headers.ContentType = new("multipart/form-data") { Parameters = { new("boundary", "owned-boundary") } };
            return body;
        }
        return new StringContent("{}", Encoding.UTF8, kind == "json" ? "application/json" : "text/plain");
    }
    private static async Task Safe400(HttpResponseMessage response)
    {
        // Never include diagnostic response/token/cookie text in an assertion or report.
        Assert.Equal(400, (int)response.StatusCode);
        Assert.Equal("application/json", response.Content.Headers.ContentType?.MediaType);
        Assert.True(response.Headers.CacheControl?.NoStore);
        Assert.Null(response.Headers.Location);
        var body = await response.Content.ReadAsStringAsync();
        Assert.True(!string.IsNullOrWhiteSpace(body), "Useful local rejection body required");
        Assert.False(new[] { "<html", "Exception", "Incorrect Content-Type", "ReadFormAsync", "NotificacionesEndpoints.cs", "__RequestVerificationToken" }
            .Any(s => body.Contains(s, StringComparison.OrdinalIgnoreCase)), "Response must not contain HTML, diagnostic or token material");
        using var json = JsonDocument.Parse(body);
        Assert.Equal(400, json.RootElement.GetProperty("status").GetInt32());
        Assert.Equal("solicitud_no_valida", json.RootElement.GetProperty("code").GetString());
    }
}
