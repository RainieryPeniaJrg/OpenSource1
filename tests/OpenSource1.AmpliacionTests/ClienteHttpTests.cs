/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
extern alias ClienteApp;
using System.Net;
using System.Net.Http.Json;
using System.Net.Sockets;
using System.Text;
using OpenSource1.Application.Services.Auth.Dtos;
using OpenSource1.AmpliacionTests.TestInfrastructure;
using S=ClienteApp::OpenSource1.Cliente.Security;
using C=ClienteApp::OpenSource1.Cliente.Services;

namespace OpenSource1.AmpliacionTests;
[Collection("AmpliacionSerial")]
public sealed class ClienteHttpTests
{
    private static S.ClienteSession Session(string user="A")=>new("handle",user,"synthetic-"+user,DateTimeOffset.UtcNow.AddHours(1));
    public static readonly Guid ProductId=Guid.Parse("11111111-1111-1111-1111-111111111111");
    public static string ProductJson=>"{\"id\":\""+ProductId+"\",\"codigo\":\"P01\",\"nombre\":\"Producto propio\",\"precioVenta\":12.50,\"existencia\":3.125,\"categoriaNombre\":\"General\",\"unidadMedidaNombre\":\"Unidad\",\"unidadMedidaBaseDecimales\":3,\"costoUnitario\":900,\"createdBy\":\"private-not-presented\"}";
    private static HttpResponseMessage Json(string json)=>new(HttpStatusCode.OK){Content=new StringContent(json,Encoding.UTF8,"application/json")};
    private sealed class Reply(Func<HttpRequestMessage,CancellationToken,Task<HttpResponseMessage>> send):HttpMessageHandler
    { protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage r,CancellationToken ct)=>send(r,ct); }
    private static C.ClienteApiClient Client(Func<HttpRequestMessage,CancellationToken,Task<HttpResponseMessage>> reply)=>new(new HttpClient(new Reply(reply)){Timeout=Timeout.InfiniteTimeSpan},TimeProvider.System);

    [Fact]
    public async Task ConcurrentBearerMessagesNeverCrossUsers()
    {
        var wrong=0;var count=0;
        var client=Client(async (r,ct)=>{
            await Task.Yield();Interlocked.Increment(ref count);
            var user=r.RequestUri!.Query.Contains("codigo=A")?"A":"B";
            if(r.Headers.Authorization?.Parameter!="synthetic-"+user||r.Headers.Authorization.Scheme!="Bearer") Interlocked.Increment(ref wrong);
            return Json("{\"items\":[],\"pagina\":1,\"tamanoPagina\":20,\"total\":0,\"totalPaginas\":0}");
        });
        var results=await Task.WhenAll(Enumerable.Range(0,400).Select(i=>client.CatalogoAsync(Session(i%2==0?"A":"B"),new(Codigo:i%2==0?"A":"B"),default)));
        Assert.Equal(400,count);Assert.Equal(0,wrong);Assert.All(results,x=>Assert.Equal(200,x.Status));
    }

    [Fact]
    public async Task CatalogQueryAndReturnState()
    {
        string query="";
        var client=Client((r,ct)=>{query=r.RequestUri!.AbsoluteUri;return Task.FromResult(Json("{\"items\":["+ProductJson+"],\"pagina\":2,\"tamanoPagina\":20,\"total\":3000000000,\"totalPaginas\":150000000}"));});
        var result=await client.CatalogoAsync(Session(),new(Pagina:2,Codigo:"A & B",Nombre:"ñ/?",CategoriaCodigo:"C",CategoriaNombre:"Cat",UnidadMedidaCodigo:"U",UnidadMedidaNombre:"Und",PrecioVenta:">10",Existencia:"<5",StockState:"all",OrdenarPor:"Nombre",Descendente:true),default);
        Assert.Equal(200,result.Status);Assert.Equal(3000000000L,result.Data!.Total);Assert.Single(result.Data.Items);
        foreach(var part in new[]{"http://api:8080/api/productos?","pagina=2","tamanoPagina=20","codigo=A%20%26%20B","nombre=%C3%B1%2F%3F","categoriaCodigo=C","categoriaNombre=Cat","unidadMedidaCodigo=U","unidadMedidaNombre=Und","precioVenta=%3E10","existencia=%3C5","stockState=all","ordenarPor=Nombre","descendente=true"}) Assert.Contains(part,query);
        Assert.Equal(3.125m,result.Data.Items[0].Existencia);Assert.Equal((short)3,result.Data.Items[0].UnidadMedidaBaseDecimales);
        Assert.DoesNotContain("Costo",string.Join(",",typeof(C.ClienteProducto).GetProperties().Select(x=>x.Name)));
    }

    [Fact]
    public async Task JsonShapeEmptyAndStatusOnlyErrorsAreDistinct()
    {
        foreach(var malformed in new[]{"{}","null","{","{\"items\":[],\"pagina\":1,\"tamanoPagina\":20,\"total\":-1,\"totalPaginas\":0}","{\"items\":[{}],\"pagina\":1,\"tamanoPagina\":20,\"total\":1,\"totalPaginas\":1}"})
        { var r=await Client((_,_)=>Task.FromResult(Json(malformed))).CatalogoAsync(Session(),new(),default);Assert.Equal(503,r.Status);Assert.True(r.Data is null); }
        var empty=await Client((_,_)=>Task.FromResult(Json("{\"items\":[],\"pagina\":1,\"tamanoPagina\":20,\"total\":0,\"totalPaginas\":0}"))).CatalogoAsync(Session(),new(),default);
        Assert.Equal(200,empty.Status);Assert.Empty(empty.Data!.Items);
        var calls=0;var missing=await Client((_,_)=>{calls++;return Task.FromResult(new HttpResponseMessage(HttpStatusCode.NotFound));}).ProductoAsync(Session(),ProductId,default);
        Assert.Equal(404,missing.Status);Assert.Equal(1,calls);
        var mismatch=await Client((_,_)=>Task.FromResult(Json(ProductJson.Replace(ProductId.ToString(),Guid.Empty.ToString())))).ProductoAsync(Session(),ProductId,default);Assert.Equal(503,mismatch.Status);
    }

    [Fact]
    public async Task RetryPolicyAndLoginValidation()
    {
        foreach(var status in new[]{400,401,403,404,500,599,600})
        {
            int calls=0;var client=Client((_,_)=>{calls++;return Task.FromResult(new HttpResponseMessage((HttpStatusCode)status));});
            var r=await client.MeAsync(Session(),default);Assert.Equal(status>=500?503:status,r.Status);Assert.Equal(status is >=500 and <600?2:1,calls);
            calls=0;await client.LoginAsync(new(){UserNameOrEmail="synthetic",Password="x"},default);Assert.Equal(1,calls);
        }
        foreach(var json in new[]{"{}","{\"userId\":\"A\",\"email\":\"a@invalid\",\"fullName\":\"A\",\"roles\":[],\"permissions\":[],\"accessToken\":\"synthetic\",\"expiresAtUtc\":\"2000-01-01T00:00:00Z\"}"})
        { var r=await Client((_,_)=>Task.FromResult(Json(json))).LoginAsync(new(){UserNameOrEmail="a",Password="x"},default);Assert.Equal(503,r.Status);Assert.True(r.Data is null); }
        var large=await Client((_,_)=>Task.FromResult(Json(new string('x',1048577)))).MeAsync(Session(),default);Assert.Equal(503,large.Status);
        int attempt=0;var recovered=await Client((_,_)=>Task.FromResult(++attempt==1?new HttpResponseMessage(HttpStatusCode.BadGateway):Json(ProductJson))).ProductoAsync(Session(),ProductId,default);Assert.Equal(200,recovered.Status);Assert.Equal(2,attempt);
    }

    [Fact]
    public async Task OptionalDisplayStringsDoNotInventAnAuthorizationRule()
    {
        // Existing AuthService explicitly emits empty strings when display/email values are absent.
        var auth=new AuthResponse("A","","",["Vendedor"],[],"synthetic-opaque",DateTimeOffset.UtcNow.AddMinutes(20));
        var authJson=System.Text.Json.JsonSerializer.Serialize(auth,new System.Text.Json.JsonSerializerOptions(System.Text.Json.JsonSerializerDefaults.Web));
        var login=await Client((_,_)=>Task.FromResult(Json(authJson))).LoginAsync(new(){UserNameOrEmail="synthetic",Password="x"},default);
        Assert.Equal(200,login.Status);Assert.True(login.Data?.UserId=="A");
        var current=await Client((_,_)=>Task.FromResult(Json("{\"userId\":\"A\",\"userName\":\"\",\"email\":\"\",\"profileImagePath\":null,\"roles\":[\"Vendedor\"],\"permissions\":[]}"))).MeAsync(Session(),default);
        Assert.Equal(200,current.Status);Assert.True(current.Data?.Roles.Contains("Vendedor"));
    }

    [Fact]
    public async Task NetworkRetryIsGetOnlyAndIdentityJsonMustBeComplete()
    {
        int attempts=0;
        var retry=Client((_,_)=>{if(Interlocked.Increment(ref attempts)==1)throw new IOException("synthetic network failure");return Task.FromResult(Json(ProductJson));});
        Assert.Equal(200,(await retry.ProductoAsync(Session(),ProductId,default)).Status);Assert.Equal(2,attempts);
        attempts=0;var post=Client((_,_)=>{attempts++;throw new HttpRequestException("synthetic failure");});
        Assert.Equal(503,(await post.LoginAsync(new(){UserNameOrEmail="synthetic",Password="x"},default)).Status);Assert.Equal(1,attempts);
        foreach(var malformed in new[]{"{}","{\"userId\":null,\"userName\":\"a\",\"email\":\"a@invalid\",\"roles\":[],\"permissions\":[]}","{\"userId\":\"A\",\"userName\":\"a\",\"email\":\"a@invalid\",\"roles\":null,\"permissions\":[]}","{\"userId\":\"A\",\"userName\":\"a\",\"email\":\"a@invalid\",\"roles\":[],\"permissions\":null}"})
        {var result=await Client((_,_)=>Task.FromResult(Json(malformed))).MeAsync(Session(),default);Assert.Equal(503,result.Status);Assert.True(result.Data is null);}
    }

    [Fact]
    public async Task ResponseBodyLimitIncludesUnknownLengthAndExactBoundary()
    {
        var json=ProductJson;
        foreach(var length in new[]{1048575,1048576,1048577})
        {
            var bytes=Encoding.UTF8.GetBytes(json+new string(' ',length-Encoding.UTF8.GetByteCount(json)));
            var disposed=false;
            var client=Client((_,_)=>Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK){Content=new UnknownLength(bytes,()=>disposed=true)}));
            var result=await client.ProductoAsync(Session(),ProductId,default);
            Assert.Equal(length>1048576?503:200,result.Status);Assert.True(disposed);
        }
    }
    private sealed class UnknownLength:HttpContent
    {
        private readonly byte[] data;private readonly Action dispose;
        public UnknownLength(byte[] data,Action dispose){this.data=data;this.dispose=dispose;Headers.ContentType=new("application/json");}
        protected override bool TryComputeLength(out long length){length=0;return false;}
        protected override Task SerializeToStreamAsync(Stream stream,TransportContext? context)=>stream.WriteAsync(data).AsTask();
        protected override Task<Stream> CreateContentReadStreamAsync()=>Task.FromResult<Stream>(new MemoryStream(data));
        protected override void Dispose(bool disposing){if(disposing)dispose();base.Dispose(disposing);}
    }

    [Fact]
    public async Task BodyTimeoutSharesTotalBudget()
    {
        // Real owned loopback HTTP/1 unfinished body. Closing is observed BEFORE fixture teardown.
        using var listener=new TcpListener(IPAddress.Loopback,0);listener.Start();
        int port=((IPEndPoint)listener.LocalEndpoint).Port;int connections=0;
        var closed=new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        using var safety=new CancellationTokenSource(TimeSpan.FromSeconds(17));
        var server=Task.Run(async()=>{
            using var first=await listener.AcceptTcpClientAsync(safety.Token);Interlocked.Increment(ref connections);
            var stream=first.GetStream();await ReadHeaders(stream,safety.Token);
            await Task.Delay(TimeSpan.FromSeconds(3),safety.Token);
            await stream.WriteAsync(Encoding.ASCII.GetBytes("HTTP/1.1 503 Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"),safety.Token);first.Close();
            using var second=await listener.AcceptTcpClientAsync(safety.Token);Interlocked.Increment(ref connections);
            stream=second.GetStream();await ReadHeaders(stream,safety.Token);
            await stream.WriteAsync(Encoding.ASCII.GetBytes("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 100000\r\n\r\n{"),safety.Token);
            closed.TrySetResult(await stream.ReadAsync(new byte[1],safety.Token)==0);
        });
        using var handler=new RedirectTransport(port);var client=new C.ClienteApiClient(new HttpClient(handler){Timeout=Timeout.InfiniteTimeSpan},TimeProvider.System);
        var watch=System.Diagnostics.Stopwatch.StartNew();var result=await client.MeAsync(Session(),default);
        Assert.Equal(503,result.Status);Assert.InRange(watch.Elapsed.TotalSeconds,9,12.5);Assert.Equal(2,connections);
        Assert.True(await closed.Task.WaitAsync(safety.Token));await server;
    }

    [Fact]
    public async Task CallerAbortClosesPendingBodyAndTruncationFailsClosed()
    {
        using var listener=new TcpListener(IPAddress.Loopback,0);listener.Start();
        int port=((IPEndPoint)listener.LocalEndpoint).Port;var headers=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        using var safety=new CancellationTokenSource(TimeSpan.FromSeconds(8));
        var closed=Task.Run(async()=>{using var peer=await listener.AcceptTcpClientAsync(safety.Token);var stream=peer.GetStream();await ReadHeaders(stream,safety.Token);await stream.WriteAsync(Encoding.ASCII.GetBytes("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 9999\r\n\r\n{"),safety.Token);headers.SetResult();return await stream.ReadAsync(new byte[1],safety.Token)==0;});
        using var handler=new RedirectTransport(port);var client=new C.ClienteApiClient(new HttpClient(handler){Timeout=Timeout.InfiniteTimeSpan},TimeProvider.System);
        using var abort=new CancellationTokenSource();var task=client.MeAsync(Session(),abort.Token);await headers.Task.WaitAsync(safety.Token);abort.Cancel();
        Assert.Equal(503,(await task).Status);Assert.True(await closed);
        var truncated=await Client((_,_)=>Task.FromResult(Json("{\"userId\":\"A\""))).MeAsync(Session(),default);Assert.Equal(503,truncated.Status);
    }
    private static async Task ReadHeaders(NetworkStream stream,CancellationToken ct)
    { var buffer=new byte[1];string suffix="";while(!suffix.EndsWith("\r\n\r\n")){if(await stream.ReadAsync(buffer,ct)==0)throw new IOException();suffix=(suffix+Encoding.ASCII.GetString(buffer));} }
    private sealed class RedirectTransport(int port):DelegatingHandler(new SocketsHttpHandler{AllowAutoRedirect=false})
    { protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage r,CancellationToken ct){r.RequestUri=new Uri("http://127.0.0.1:"+port+r.RequestUri!.PathAndQuery);return base.SendAsync(r,ct);} }
}
