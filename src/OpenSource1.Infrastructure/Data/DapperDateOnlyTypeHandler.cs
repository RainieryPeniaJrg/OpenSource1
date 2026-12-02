/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Data;
using Dapper;

namespace OpenSource1.Infrastructure.Data;

/// <summary>
/// Dapper (a diferencia del proveedor Npgsql de EF Core, que mapea <see cref="DateOnly"/> a
/// <c>date</c> de forma nativa) no sabe inferir el <see cref="DbType"/> de un parámetro
/// <see cref="DateOnly"/>: sin este handler, <c>SqlMapper.LookupDbType</c> lanza
/// <see cref="NotSupportedException"/> al primer intento de ejecutar una consulta con un
/// parámetro <see cref="DateOnly"/> (encontrado y verificado empíricamente contra Postgres real
/// al escribir <c>GeneradorNumeroDocumentoTests</c>).
/// </summary>
/// <remarks>
/// Se registra una sola vez, a nivel de proceso, desde
/// <see cref="DependencyInjection.AddApplicationData"/> — no ligado al constructor estático de
/// una clase de negocio concreta como <c>GeneradorNumeroDocumento</c>, que solo se ejecutaría la
/// primera vez que esa clase puntual se resuelve por DI. Registrarlo aquí garantiza que
/// cualquier repositorio Dapper que use <see cref="DateOnly"/> como parámetro, sin importar cuál
/// se resuelva primero, ya lo tenga disponible.
/// </remarks>
public sealed class DapperDateOnlyTypeHandler : SqlMapper.TypeHandler<DateOnly>
{
    public override void SetValue(IDbDataParameter parameter, DateOnly value)
    {
        parameter.DbType = DbType.Date;
        parameter.Value = value.ToDateTime(TimeOnly.MinValue);
    }

    // Npgsql puede entregar una columna date como DateTime o ya como DateOnly según la vía de lectura de Dapper
    // (p. ej. al materializar tuplas/records): se aceptan ambas.
    public override DateOnly Parse(object value) => value switch
    {
        DateOnly fecha => fecha,
        DateTime fechaHora => DateOnly.FromDateTime(fechaHora),
        _ => throw new InvalidCastException($"No se puede convertir {value.GetType()} a DateOnly."),
    };
}
