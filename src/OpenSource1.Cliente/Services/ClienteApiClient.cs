/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.WebUtilities;
using OpenSource1.Application.Services.Auth.Dtos;
using OpenSource1.Cliente.Security;

namespace OpenSource1.Cliente.Services;

/// <summary>Fixed private API, per-message bearer, one total deadline including body and retry.</summary>
public sealed class ClienteApiClient(HttpClient http,TimeProvider clock)
{
    private static readonly Uri Api=new("http://api:8080/");
    private static readonly JsonSerializerOptions JsonOptions=new(JsonSerializerDefaults.Web);
    public Task<ClienteApiResultado<AuthResponse>> LoginAsync(LoginRequest request,CancellationToken ct) =>
        Send(HttpMethod.Post,"api/auth/login",null,request,e=>{
            RequiredString(e,"userId");StringField(e,"email");StringField(e,"fullName");Strings(e,"roles");Strings(e,"permissions");RequiredString(e,"accessToken");
            var expiry=e.GetProperty("expiresAtUtc").GetDateTimeOffset();
            if(expiry<=clock.GetUtcNow()) throw new JsonException();
            return e.Deserialize<AuthResponse>(JsonOptions)!;
        },ct);
    public Task<ClienteApiResultado<CurrentUserResponse>> MeAsync(ClienteSession session,CancellationToken ct) =>
        Send(HttpMethod.Get,"api/auth/me",session,null,e=>{
            // A present string identity (including empty) is compared by ClienteAccess; mismatch is401.
            // A missing/null/non-string field is malformed dependency data, not an invented logout.
            if(e.GetProperty("userId").ValueKind!=JsonValueKind.String)throw new JsonException();
            StringField(e,"userName");StringField(e,"email");Strings(e,"roles");Strings(e,"permissions");
            return e.Deserialize<CurrentUserResponse>(JsonOptions)!;
        },ct);
    public Task<ClienteApiResultado<ClienteCatalogo>> CatalogoAsync(ClienteSession session,ClienteFiltro filtro,CancellationToken ct)
    {
        var query=QueryHelpers.AddQueryString("api/productos",new Dictionary<string,string?>{
            ["pagina"]=filtro.Pagina.ToString(System.Globalization.CultureInfo.InvariantCulture),["tamanoPagina"]=filtro.TamanoPagina.ToString(System.Globalization.CultureInfo.InvariantCulture),
            ["codigo"]=filtro.Codigo,["nombre"]=filtro.Nombre,["categoriaCodigo"]=filtro.CategoriaCodigo,["categoriaNombre"]=filtro.CategoriaNombre,
            ["unidadMedidaCodigo"]=filtro.UnidadMedidaCodigo,["unidadMedidaNombre"]=filtro.UnidadMedidaNombre,["precioVenta"]=filtro.PrecioVenta,["existencia"]=filtro.Existencia,
            ["stockState"]=filtro.StockState,["ordenarPor"]=filtro.OrdenarPor,["descendente"]=filtro.Descendente?"true":"false"});
        return Send(HttpMethod.Get,query,session,null,e=>{
            var pagina=e.GetProperty("pagina").GetInt32();var size=e.GetProperty("tamanoPagina").GetInt32();var total=e.GetProperty("total").GetInt64();var pages=e.GetProperty("totalPaginas").GetInt32();
            if(pagina!=filtro.Pagina||size!=filtro.TamanoPagina||pagina<1||size<1||size>200||total<0||pages<0||pages!=total/size+(total%size==0?0:1)) throw new JsonException();
            var array=e.GetProperty("items");if(array.ValueKind!=JsonValueKind.Array) throw new JsonException();
            var items=array.EnumerateArray().Select(Product).ToArray();
            if(items.Length>size||items.LongLength>total||items.Select(x=>x.Id).Distinct().Count()!=items.Length) throw new JsonException();
            return new ClienteCatalogo(items,pagina,size,total,pages);
        },ct);
    }
    public Task<ClienteApiResultado<ClienteProducto>> ProductoAsync(ClienteSession session,Guid id,CancellationToken ct) =>
        Send(HttpMethod.Get,"api/productos/"+id,session,null,e=>{var product=Product(e);if(product.Id!=id)throw new JsonException();return product;},ct);

    private async Task<ClienteApiResultado<T>> Send<T>(HttpMethod method,string path,ClienteSession? session,LoginRequest? login,Func<JsonElement,T> parse,CancellationToken caller)
    {
        using var deadline=new CancellationTokenSource(TimeSpan.FromSeconds(10),clock);
        using var linked=CancellationTokenSource.CreateLinkedTokenSource(caller,deadline.Token);
        var ct=linked.Token;
        for(var attempt=0;attempt<2;attempt++)
        {
            try
            {
                using var request=new HttpRequestMessage(method,new Uri(Api,path));
                if(session is not null) request.Headers.Authorization=new AuthenticationHeaderValue("Bearer",session.AccessToken);
                if(login is not null) request.Content=JsonContent.Create(login);
                using var response=await http.SendAsync(request,HttpCompletionOption.ResponseHeadersRead,ct);
                var status=(int)response.StatusCode;
                if(status is >=500 and <600&&method==HttpMethod.Get&&attempt==0) continue;
                // Error bodies are never exported, parsed or awaited. Dispose closes unread bodies.
                if(status!=200) return new(status is 400 or 401 or 403 or 404 or 409 ? status : 503,default,"upstream_status");
                if(response.Content.Headers.ContentType?.MediaType is not ("application/json" or "application/problem+json")) return Unavailable<T>();
                if(response.Content.Headers.ContentLength>1048576) return Unavailable<T>();
                await using var stream=await response.Content.ReadAsStreamAsync(ct);
                using var bytes=new MemoryStream();var buffer=new byte[8192];int read;
                while((read=await stream.ReadAsync(buffer.AsMemory(0,(int)Math.Min(buffer.Length,1048577-bytes.Length)),ct))>0)
                {
                    bytes.Write(buffer,0,read);if(bytes.Length>1048576)return Unavailable<T>();
                }
                using var doc=JsonDocument.Parse(bytes.GetBuffer().AsMemory(0,(int)bytes.Length),new(){MaxDepth=32});
                var data=parse(doc.RootElement);return new(200,data,null);
            }
            catch(OperationCanceledException) { return Unavailable<T>(); }
            catch(Exception ex) when(ex is HttpRequestException or IOException)
            {
                if(method==HttpMethod.Get&&attempt==0&&!ct.IsCancellationRequested)continue;
                return Unavailable<T>();
            }
            catch(Exception ex) when(ex is JsonException or InvalidOperationException or KeyNotFoundException or FormatException or OverflowException or ArgumentException)
            { return Unavailable<T>(); }
        }
        return Unavailable<T>();
    }
    private static ClienteApiResultado<T> Unavailable<T>()=>new(503,default,"unavailable");
    private static string StringField(JsonElement element,string key)
    {
        var value=element.GetProperty(key);if(value.ValueKind!=JsonValueKind.String)throw new JsonException();return value.GetString()!;
    }
    private static string RequiredString(JsonElement element,string key)
    {
        var value=StringField(element,key);if(string.IsNullOrWhiteSpace(value))throw new JsonException();return value;
    }
    private static void Strings(JsonElement e,string key)
    {
        var value=e.GetProperty(key);if(value.ValueKind!=JsonValueKind.Array||value.EnumerateArray().Any(x=>x.ValueKind!=JsonValueKind.String||string.IsNullOrWhiteSpace(x.GetString())))throw new JsonException();
    }
    private static ClienteProducto Product(JsonElement e)
    {
        var id=e.GetProperty("id").GetGuid();var decimals=e.GetProperty("unidadMedidaBaseDecimales").GetInt16();
        if(id==Guid.Empty||decimals is <0 or >6)throw new JsonException();
        return new(id,RequiredString(e,"codigo"),RequiredString(e,"nombre"),e.GetProperty("precioVenta").GetDecimal(),e.GetProperty("existencia").GetDecimal(),RequiredString(e,"categoriaNombre"),RequiredString(e,"unidadMedidaNombre"),decimals);
    }
}
