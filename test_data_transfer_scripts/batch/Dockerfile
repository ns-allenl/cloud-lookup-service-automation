FROM artifactory-rd.netskope.io/stork-develop/builder-ubuntu-java17:1.0.0 AS builder


WORKDIR /app

# Copy pom.xml first to leverage Docker cache for dependencies
COPY pom.xml .
# Optional: Download dependencies first if pom.xml changes less often than source
# RUN mvn dependency:go-offline

# Copy the source code
COPY src ./src

# Build the project and package the fat JAR (skipping tests)
# Removed redundant -Dmaven.compiler flags as <release> is set in pom.xml
RUN mvn clean package -DskipTests

# --- Runtime Stage ---
# Use a slim JRE image for a smaller final size
FROM artifactory-rd.netskope.io/stork-develop/builder-ubuntu-java17:1.0.0 AS runtime

WORKDIR /app

# Copy the executable JAR from the builder stage
COPY --from=builder /app/target .

# Create log directory (optional, if your application logs to /app/log)
RUN mkdir -p /app/log

# Copy the entrypoint script and make it executable
COPY ./scripts/entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

# Add runner user
RUN useradd -m runner

# Change ownership of the app directory to the runner user
RUN chown -R runner:runner /app

# Switch to the runner user for security
USER runner

# Set the entrypoint script to run when the container starts
ENTRYPOINT ["/app/entrypoint.sh"]
