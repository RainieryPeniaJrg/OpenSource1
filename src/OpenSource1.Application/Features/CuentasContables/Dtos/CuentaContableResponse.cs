/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.CuentasContables.Dtos;

/// <summary>
/// DTO de lectura para CuentaContable. Usa propiedades init (no record posicional) para que Dapper
/// pueda poblar la instancia sin requerir coincidencia exacta del constructor con los tipos del
/// DataReader de Npgsql. <see cref="Xmin"/> es el token de concurrencia optimista (Postgres
/// <c>xmin</c>) que el cliente debe reenviar en el PUT.
/// </summary>
public sealed class CuentaContableResponse
{
    public Guid Id { get; init; }
    public string Numero { get; init; } = string.Empty;
    public string Nombre { get; init; } = string.Empty;
    public TipoCuentaContable TipoCuenta { get; init; }
    public TipoResultadoCuenta TipoResultado { get; init; }
    public bool PosteoDirecto { get; init; }
    public bool Bloqueada { get; init; }
    public int Sangria { get; init; }
    public long Xmin { get; init; }
    public DateTime CreatedAtUtc { get; init; }
    public DateTime? UpdatedAtUtc { get; init; }
    public string CreatedBy { get; init; } = string.Empty;
    public string? UpdatedBy { get; init; }
}
