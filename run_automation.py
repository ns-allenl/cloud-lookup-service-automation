#!/usr/bin/env python3
"""
Main entry point for the CloudLookup Service test automation framework
"""

import sys
import os
import argparse
import subprocess
from pathlib import Path
from datetime import datetime

# Add automation framework to Python path
framework_path = Path(__file__).parent / "automation_framework"
sys.path.insert(0, str(framework_path))

# Import from core compatibility layer for backward compatibility
from core.test_framework import AutomationFramework

def parse_arguments():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description="CloudLookup Service Test Automation Framework",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
CloudLookup Service Testing Examples:
  %(prog)s --list                                    # List all available test cases
  %(prog)s --all                                     # Run all CloudLookup test cases
  %(prog)s --case "1.2.1 URLF ReleaseDB - n_nrds_v4" # Run specific test case
  %(prog)s --case "1.2.9*"                          # Run test cases matching pattern
  %(prog)s --all                                     # Run all test cases
          %(prog)s --case "1.2.1*"                            # Run test with default interval hours
Framework Testing Examples:
  %(prog)s --pytest                                  # Run basic framework tests (pytest_tests.py)
  %(prog)s --pytest-all                              # Run all pytest tests (basic + regression)
  %(prog)s --pytest --test-function test_database_connections # Run specific test
  %(prog)s --pytest --coverage                       # Run with coverage report
        """
    )
    
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--list', '-l', action='store_true',
                      help='List all available test cases')
    group.add_argument('--all', '-a', action='store_true',
                      help='Run all pytest tests (pytest_tests.py + regression_tests.py)')
    group.add_argument('--case', '-c', type=str,
                      help='Run a specific test case (supports wildcards with *)')

    group.add_argument('--pytest', action='store_true',
                      help='Run basic pytest framework tests (pytest_tests.py)')
    group.add_argument('--pytest-all', action='store_true',
                      help='Run all pytest tests (pytest_tests.py + regression_tests.py)')
    
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Enable verbose output')
    parser.add_argument('--report-only', action='store_true',
                       help='Generate report only (skip test execution)')
    parser.add_argument('--test-function', type=str,
                       help='Run specific pytest test function (use with --pytest)')
    parser.add_argument('--coverage', action='store_true',
                       help='Generate coverage report (use with --pytest)')
    
    # TestRail integration options
    parser.add_argument('--robin', action='store_true',
                       help='Enable TestRail integration via pytest_robin')
    parser.add_argument('--tr-config', type=str, default='robin.cfg',
                       help='Path to TestRail config file (default: robin.cfg)')
    parser.add_argument('--tr-testrun-name', type=str,
                       help='TestRail test run name')
    
    # Batch job configuration
    
    
    return parser.parse_args()

def filter_test_cases_by_pattern(available_cases, pattern):
    """Filter test cases by pattern (supports wildcards)"""
    import fnmatch
    
    if '*' in pattern:
        return [case for case in available_cases if fnmatch.fnmatch(case, pattern)]
    else:
        return [case for case in available_cases if case == pattern]

def run_pytest_tests(args, project_root):
    """Run pytest tests with specified options"""
    framework_path = Path(project_root) / "automation_framework"
    
    # Set up environment
    env = os.environ.copy()
    env['PYTHONPATH'] = str(framework_path)
    
    # Change to tests directory
    original_cwd = os.getcwd()
    os.chdir(framework_path / "tests")
    
    # Build pytest command - select test files based on args
    if hasattr(args, 'pytest_all') and args.pytest_all:
        # --pytest-all flag: run all pytest test files
        test_files = ["pytest_tests.py", "regression_tests.py"]
        print("Running ALL pytest tests (basic + regression)...")
    else:
        # --pytest flag: run only basic framework tests
        test_files = ["pytest_tests.py"]
        print("Running basic pytest framework tests...")
    
    cmd = [sys.executable, "-m", "pytest"] + test_files + ["-v"]
    
    # Add TestRail integration if requested
    if hasattr(args, 'robin') and args.robin:
        cmd.append("--robin")
        if hasattr(args, 'tr_config') and args.tr_config:
            cmd.extend(["--tr-config", args.tr_config])
        elif os.path.exists(os.path.join(project_root, "robin.cfg")):
            cmd.extend(["--tr-config", os.path.join(project_root, "robin.cfg")])
        
        if hasattr(args, 'tr_testrun_name') and args.tr_testrun_name:
            cmd.extend(["--tr-testrun-name", args.tr_testrun_name])
    
    # Add test selection options
    if args.test_function:
        cmd.extend(["-k", args.test_function])
    
    # Add coverage
    if args.coverage:
        cmd.extend([
            "--cov=../core",
            f"--cov-report=html:reports/coverage",
            "--cov-report=term-missing"
        ])
    
    # Add HTML report (if pytest-html is available)
    cmd.append("--tb=short")
    
    # Check if pytest-html is available
    try:
        import pytest_html
        # Use absolute path to ensure reports go to project root/reports
        reports_dir = os.path.join(project_root, "reports")
        os.makedirs(reports_dir, exist_ok=True)
        html_path = os.path.join(reports_dir, "pytest_report.html")
        cmd.extend([
            f"--html={html_path}",
            "--self-contained-html"
        ])
        html_available = True
    except ImportError:
        print("Note: pytest-html not installed, skipping HTML report generation")
        html_available = False
    
    print("Running pytest framework tests...")
    print("Command:", " ".join(cmd))
    print("-" * 60)
    
    try:
        result = subprocess.run(cmd, env=env)
        os.chdir(original_cwd)
        
        if result.returncode == 0:
            print("\n" + "=" * 60)
            print("All pytest tests passed!")
        else:
            print(f"\nPytest tests failed with exit code: {result.returncode}")
        
        if html_available:
            print(f"HTML report: reports/pytest_report.html")
        if args.coverage:
            print(f"Coverage report: reports/coverage/index.html")
        
        return result.returncode == 0
        
    except Exception as e:
        os.chdir(original_cwd)
        print(f"Error running pytest: {e}")
        return False

def main():
    """Main execution function"""
    args = parse_arguments()
    project_root = str(Path(__file__).parent)
    automation = AutomationFramework(project_root)
    
    print("CloudLookup Service Test Automation Framework")
    print("=" * 60)
    
    try:
        # List available test cases
        if args.list:
            available_cases = automation.list_test_cases()
            print(f"Available test cases ({len(available_cases)}):")
            print("-" * 40)
            for i, case in enumerate(available_cases, 1):
                print(f"{i:2d}. {case}")
            return 0
        
        # Run pytest tests
        if args.pytest or args.pytest_all:
            success = run_pytest_tests(args, project_root)
            return 0 if success else 1
        
        # Batch job is always enabled
        submit_batch_job = True
        
        print("Batch job submission: ENABLED (using default interval hours from config)")
        
        # Determine which test cases to run
        if args.all:
            # --all runs pytest tests (both pytest_tests.py and regression_tests.py)
            print("Running ALL pytest tests (pytest_tests.py + regression_tests.py)...")
            args.pytest_all = True  # Set pytest_all flag to run both test files
            success = run_pytest_tests(args, project_root)
            return 0 if success else 1
        elif args.case:
            # Check if --robin was specified with --case
            if args.robin:
                print(" WARNING: --robin (TestRail integration) is not supported with --case")
                print("   --case runs CloudLookup business tests, which don't have TestRail integration")
                print("   To use TestRail integration, use:")
                print("     python run_automation.py --pytest --robin       (basic pytest tests)")
                print("     python run_automation.py --pytest-all --robin   (all pytest tests)")
                print("")
            
            available_cases = automation.list_test_cases()
            matching_cases = filter_test_cases_by_pattern(available_cases, args.case)
            
            if not matching_cases:
                print(f"No test cases found matching pattern: {args.case}")
                print(f"Available cases: {', '.join(available_cases)}")
                return 1
            
            print(f"Running CloudLookup business test case(s) matching '{args.case}': {', '.join(matching_cases)}")
            results = automation.run_multiple_test_cases(matching_cases, submit_batch_job)

        # Generate report
        automation.test_results = results
        
        # Use unified reports directory
        reports_dir = Path(project_root) / "reports"
        reports_dir.mkdir(exist_ok=True)
        
        # Only generate HTML report for --case command (no MD file)
        html_report_path = reports_dir / "automation_report.html"
        
        # Always generate HTML report (pytest-html is only needed for pytest tests, not business tests)
        try:
            html_content = automation.generate_html_report()
            with open(html_report_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            print(f"Automation HTML report generated: {html_report_path}")
        except Exception as e:
            print(f"Error generating HTML report: {e}")
            print("HTML report generation failed")
        
        print(f"HTML report generated: {html_report_path}")
        
        # Print summary
        successful_tests = [r for r in results if r.get('overall_success', False)]
        failed_tests = [r for r in results if not r.get('overall_success', False)]
        
        print(f"\nTest Summary:")
        print(f"  Total tests: {len(results)}")
        print(f"  Successful: {len(successful_tests)}")
        print(f"  Failed: {len(failed_tests)}")
        
        if submit_batch_job:
            successful_batch_jobs = [r for r in results if r.get('batch_job', {}).get('success', False)]
            failed_batch_jobs = [r for r in results if r.get('batch_job', {}).get('success') == False]
            print(f"  Batch jobs submitted: {len(successful_batch_jobs)}")
            print(f"  Batch jobs failed: {len(failed_batch_jobs)}")
        
        return 0 if len(failed_tests) == 0 else 1
        
    except Exception as e:
        print(f"Error: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
