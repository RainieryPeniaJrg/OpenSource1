/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System;
using System.Security.Cryptography;

namespace OpenSource1.SmokeTests.TestInfrastructure;

// Publication-copy credentials: shared per test host, never a public demo key.
internal static class PublicationCredentials
{
    internal static string SeedPassword { get; } = ReadOrGenerate("AXION_TEST_SEED_PASSWORD");
    internal static string DatabasePassword { get; } = ReadOrGenerate("AXION_TEST_DATABASE_PASSWORD");
    internal static string UserPassword1 { get; } = ReadOrGenerate("AXION_TEST_USERPASSWORD1");
    internal static string UserPassword2 { get; } = ReadOrGenerate("AXION_TEST_USERPASSWORD2");

    private static string ReadOrGenerate(string environmentName)
    {
        var supplied = Environment.GetEnvironmentVariable(environmentName);
        return string.IsNullOrWhiteSpace(supplied)
            ? "Aa9!" + Convert.ToHexString(RandomNumberGenerator.GetBytes(24))
            : supplied;
    }
}
